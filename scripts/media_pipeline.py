#!/usr/bin/env python3
"""Offline local video-to-subtitle pipeline; never installs or downloads assets."""
from __future__ import annotations
import argparse, importlib, inspect, json, math, os, re, shutil, subprocess, sys, tempfile, unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

@dataclass(frozen=True)
class Media:
    duration: float
    format: str
    audio_index: int
    audio_codec: str

@dataclass(frozen=True)
class Chunk:
    index: int
    start: float
    end: float

@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str
    chunk: int

@dataclass(frozen=True)
class TimedWord:
    start: float
    end: float
    text: str

class PipelineError(RuntimeError):
    pass

def local_file(value: str, label: str) -> Path:
    raw=Path(value).expanduser()
    if raw.is_symlink(): raise PipelineError(f"{label} must not be a symbolic link.")
    try: path=raw.resolve(strict=True)
    except (OSError,RuntimeError) as exc: raise PipelineError(f"{label} is unavailable.") from exc
    if not path.is_file(): raise PipelineError(f"{label} must be a regular file.")
    try:
        with path.open("rb") as f: f.read(1)
    except OSError as exc: raise PipelineError(f"{label} is not readable.") from exc
    return path

def local_dir(value: str, label: str) -> Path:
    raw=Path(value).expanduser()
    if raw.is_symlink(): raise PipelineError(f"{label} must not be a symbolic link.")
    try: path=raw.resolve(strict=True)
    except (OSError,RuntimeError) as exc: raise PipelineError(f"{label} is unavailable.") from exc
    if not path.is_dir(): raise PipelineError(f"{label} must be an existing directory.")
    return path

def executable(value: str|None, name: str) -> str:
    found=shutil.which(value or name)
    if not found: raise PipelineError(f"{name} is unavailable; automatic installation is disabled.")
    return found

def command(args: Sequence[str], timeout: float, limit: int=2_000_000) -> subprocess.CompletedProcess[str]:
    if not args or any(not isinstance(x,str) or "\x00" in x for x in args):
        raise PipelineError("Invalid command arguments.")
    try:
        result=subprocess.run(list(args),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            text=True,encoding="utf-8",errors="replace",timeout=timeout,shell=False,check=False)
    except FileNotFoundError as exc: raise PipelineError(f"{Path(args[0]).name} executable not found.") from exc
    except subprocess.TimeoutExpired as exc: raise PipelineError(f"{Path(args[0]).name} timed out.") from exc
    except OSError as exc: raise PipelineError(f"Could not start {Path(args[0]).name}.") from exc
    if len((result.stdout or "").encode("utf-8"))>limit: raise PipelineError("Tool output exceeded metadata limit.")
    if result.returncode:
        detail=re.sub(r"\s+"," ",result.stderr or "").strip()[:3000]
        raise PipelineError(f"{Path(args[0]).name} failed ({result.returncode}): {detail}")
    return result

def probe(path: Path, ffprobe: str) -> Media:
    args=[ffprobe,"-v","error","-protocol_whitelist","file","-show_entries",
          "format=duration,format_name:stream=index,codec_type,codec_name","-of","json",str(path)]
    try:
        data=json.loads(command(args,60).stdout)
        duration=float(data["format"]["duration"])
        streams=data["streams"]
        audio=next(s for s in streams if s.get("codec_type")=="audio")
        index=int(audio["index"])
    except PipelineError: raise
    except (ValueError,TypeError,KeyError,StopIteration,json.JSONDecodeError) as exc:
        raise PipelineError("FFprobe returned invalid metadata or the file has no audio stream.") from exc
    if not math.isfinite(duration) or duration<=0 or index<0: raise PipelineError("Invalid media duration or audio stream.")
    return Media(duration,str(data["format"].get("format_name","unknown")),index,str(audio.get("codec_name","unknown")))

def chunks_for(duration: float, seconds: float, overlap: float) -> list[Chunk]:
    if not math.isfinite(duration) or duration<=0: raise PipelineError("Media duration must be finite and positive.")
    if not math.isfinite(seconds) or not 30<=seconds<=1800: raise PipelineError("Chunk length must be 30–1,800 seconds.")
    if not math.isfinite(overlap) or not 0<=overlap<=30 or overlap>=seconds:
        raise PipelineError("Overlap must be 0–30 seconds and shorter than a chunk.")
    result=[]; start=0.0
    while start<duration:
        end=min(start+seconds,duration); result.append(Chunk(len(result)+1,start,end))
        if end>=duration: break
        start=end-overlap
        if len(result)>1000: raise PipelineError("Media requires more than 1,000 chunks.")
    return result

def load_model(value: str, threads: int) -> Any:
    path=local_dir(value,"Model directory")
    for name in ("config.json","model.bin","tokenizer.json"):
        file=path/name
        if file.is_symlink() or not file.is_file():
            raise PipelineError(f"Local model incomplete ({name} missing); no download will occur.")
    try:
        cls=importlib.import_module("faster_whisper").WhisperModel
        if "local_files_only" not in inspect.signature(cls).parameters:
            raise PipelineError("Faster-Whisper offline loading cannot be confirmed.")
        return cls(str(path),device="cpu",compute_type="int8",cpu_threads=threads,num_workers=1,local_files_only=True)
    except PipelineError: raise
    except (ImportError,AttributeError) as exc:
        raise PipelineError("faster-whisper is not installed; no package will be installed.") from exc
    except Exception as exc: raise PipelineError(f"Local model could not be loaded ({type(exc).__name__}).") from exc

def extract(ffmpeg: str, source: Path, stream: int, chunk: Chunk, output: Path, timeout: float) -> None:
    args=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-protocol_whitelist","file",
          "-ss",f"{chunk.start:.3f}","-i",str(source),"-t",f"{chunk.end-chunk.start:.3f}",
          "-map",f"0:{stream}","-vn","-sn","-dn","-ac","1","-ar","16000","-c:a","pcm_s16le","-n",str(output)]
    command(args,timeout,12_000)
    if not output.is_file() or output.stat().st_size<=44: raise PipelineError(f"No usable audio for chunk {chunk.index}.")

def cues_from(segments: Any, chunk: Chunk, duration: float) -> list[Cue]:
    result=[]
    for segment in segments:
        try: start,end=float(segment.start),float(segment.end); text=segment.text.strip()
        except (AttributeError,TypeError,ValueError): continue
        if not text or not math.isfinite(start) or not math.isfinite(end) or end<=start: continue
        a=max(chunk.start,min(chunk.end,chunk.start+start))
        b=max(chunk.start,min(chunk.end,chunk.start+end,duration))
        if b>a: result.append(Cue(a,b,text,chunk.index))
    return result

def word_tokens(segment: Any, chunk: Chunk, duration: float) -> list[TimedWord] | None:
    raw = getattr(segment, "words", None)
    if raw is None:
        return None
    try:
        values = list(raw)
    except TypeError:
        return None
    if not values:
        return None
    words = []
    for item in values:
        try:
            start, end = float(item.start), float(item.end)
            token = item.word
        except (AttributeError, TypeError, ValueError):
            return None
        if not isinstance(token, str) or not token.strip() or not math.isfinite(start) or not math.isfinite(end) or end <= start:
            return None
        start = max(chunk.start, min(chunk.end, chunk.start + start))
        end = max(chunk.start, min(chunk.end, chunk.start + end, duration))
        if end <= start:
            return None
        words.append(TimedWord(start, end, token))
    return words


def _word_text(words: list[TimedWord], max_cpl: int | None) -> str:
    if max_cpl is None:
        return "".join(item.text for item in words).strip()
    lines = []
    current = ""
    for item in words:
        token = item.text
        candidate = current + token
        if current and len(candidate.strip()) > max_cpl:
            lines.append(current.rstrip())
            current = token.strip()
        else:
            current = candidate if current else token.strip()
    if current.strip():
        lines.append(current.rstrip())
    return "\\n".join(lines)


def _sentence_end(token: str) -> bool:
    return re.search(r"""[.!?。！？…][\\\"'’”»）)\\]}}]*$""", token.strip()) is not None


def _fits_word_group(words: list[TimedWord], max_duration: float, max_cpl: int,
                     max_lines: int, max_cps: float | None) -> bool:
    duration = words[-1].end - words[0].start
    if duration > max_duration:
        return False
    rendered = _word_text(words, max_cpl)
    lines = rendered.splitlines() or [rendered]
    if len(lines) > max_lines:
        return False
    visible_chars = len(re.sub(r"\\s", "", rendered))
    return max_cps is None or duration <= 0 or visible_chars / duration <= max_cps


def segment_word_timestamps(words: list[TimedWord], chunk_index: int, *,
                            max_duration: float = 6.0, max_cpl: int = 42,
                            max_lines: int = 2, max_cps: float | None = None,
                            max_gap: float = 0.8) -> list[Cue]:
    if not words:
        return []
    ordered = sorted(words, key=lambda item: (item.start, item.end))
    cues = []
    current: list[TimedWord] = []

    def emit() -> None:
        if current:
            text = _word_text(current, max_cpl)
            if text:
                cues.append(Cue(current[0].start, current[-1].end, text, chunk_index))

    for word in ordered:
        if current:
            gap = word.start - current[-1].end
            boundary = gap > max_gap or _sentence_end(current[-1].text)
            if boundary or not _fits_word_group(current + [word], max_duration, max_cpl, max_lines, max_cps):
                emit()
                current = []
        current.append(word)
    emit()
    return cues


def cues_from_word_timestamps(segments: Any, chunk: Chunk, duration: float, *,
                              max_duration: float = 6.0, max_cpl: int = 42,
                              max_lines: int = 2, max_cps: float | None = None,
                              max_gap: float = 0.8) -> tuple[list[Cue], dict[str, int]]:
    cues = []
    word_timed_segments = 0
    segment_level_fallbacks = 0
    for segment in segments:
        words = word_tokens(segment, chunk, duration)
        if words is None:
            segment_level_fallbacks += 1
            cues.extend(cues_from([segment], chunk, duration))
        else:
            word_timed_segments += 1
            cues.extend(segment_word_timestamps(
                words, chunk.index, max_duration=max_duration, max_cpl=max_cpl,
                max_lines=max_lines, max_cps=max_cps, max_gap=max_gap))
    return cues, {"word_timed_segments": word_timed_segments,
                  "segment_level_fallbacks": segment_level_fallbacks}


def normalize(text: str) -> str:
    value=unicodedata.normalize("NFKC",text).casefold()
    return " ".join("".join(c for c in value if c.isalnum() or c.isspace()).split())

def reconcile(cues: list[Cue], chunks: list[Chunk]) -> tuple[list[Cue],int]:
    centers={c.index:(c.start+c.end)/2 for c in chunks}; kept=[]; removed=0
    for cue in sorted(cues,key=lambda c:(c.start,c.end,c.chunk)):
        key=normalize(cue.text); match=None
        for i in range(max(0,len(kept)-8),len(kept)):
            old=kept[i]; overlap=max(0.0,min(old.end,cue.end)-max(old.start,cue.start))
            shorter=min(old.end-old.start,cue.end-cue.start)
            if old.chunk!=cue.chunk and key and key==normalize(old.text) and shorter>0 and overlap/shorter>=.65 and abs(old.start-cue.start)<=1.5:
                match=i; break
        if match is None: kept.append(cue)
        else:
            old=kept[match]
            od=abs((old.start+old.end)/2-centers.get(old.chunk,old.start))
            nd=abs((cue.start+cue.end)/2-centers.get(cue.chunk,cue.start))
            if nd<od: kept[match]=cue
            removed+=1
    return sorted(kept,key=lambda c:(c.start,c.end)),removed

def stamp(value: float, marker: str) -> str:
    if not math.isfinite(value) or value<0: raise PipelineError("Invalid subtitle timestamp.")
    ms=round(value*1000); h,ms=divmod(ms,3_600_000); m,ms=divmod(ms,60_000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02}{marker}{ms:03}"

def render(cues: list[Cue], fmt: str) -> str:
    lines=["WEBVTT",""] if fmt=="vtt" else []
    for i,c in enumerate(cues,1):
        marker="." if fmt=="vtt" else ","
        a,b=stamp(c.start,marker),stamp(c.end,marker)
        lines.extend([f"{a} --> {b}",c.text,""] if fmt=="vtt" else [str(i),f"{a} --> {b}",c.text,""])
    return "\n".join(lines).rstrip()+"\n"

def write_new(path: Path, content: str) -> None:
    try:
        with path.open("x",encoding="utf-8",newline="\n") as f: f.write(content)
    except FileExistsError as exc: raise PipelineError(f"Refusing to overwrite {path.name}.") from exc
    except OSError as exc: raise PipelineError(f"Could not write {path.name}.") from exc

def run(args: argparse.Namespace) -> dict[str,Any]:
    source=local_file(args.input,"Input media"); out=local_dir(args.output_dir,"Output directory")
    if args.max_duration<=0 or args.max_duration>86400: raise PipelineError("Maximum duration must be 1 second–24 hours.")
    ffprobe,ffmpeg=executable(args.ffprobe,"ffprobe"),executable(args.ffmpeg,"ffmpeg")
    media=probe(source,ffprobe)
    if media.duration>args.max_duration: raise PipelineError("Media exceeds configured maximum duration.")
    chunks=chunks_for(media.duration,args.chunk_seconds,args.overlap_seconds)
    max_cue_duration = getattr(args, "max_cue_duration", 6.0)
    max_cpl = getattr(args, "max_cpl", 42)
    max_lines = getattr(args, "max_lines", 2)
    max_cps = getattr(args, "max_cps", None)
    max_word_gap = getattr(args, "max_word_gap", 0.8)
    word_timestamps = getattr(args, "word_timestamps", True)
    if not math.isfinite(max_cue_duration) or not 0.5 <= max_cue_duration <= 15:
        raise PipelineError("Maximum cue duration must be 0.5–15 seconds.")
    if not isinstance(max_cpl, int) or isinstance(max_cpl, bool) or not 10 <= max_cpl <= 100:
        raise PipelineError("Maximum characters per line must be 10–100.")
    if not isinstance(max_lines, int) or isinstance(max_lines, bool) or not 1 <= max_lines <= 3:
        raise PipelineError("Maximum cue lines must be 1–3.")
    if max_cps is not None and (not math.isfinite(max_cps) or not 1 <= max_cps <= 60):
        raise PipelineError("Maximum reading speed must be 1–60 characters per second.")
    if not math.isfinite(max_word_gap) or not 0 <= max_word_gap <= 3:
        raise PipelineError("Maximum inter-word gap must be 0–3 seconds.")
    model=load_model(args.model_dir,args.cpu_threads)
    try: work=Path(tempfile.mkdtemp(prefix="anime-subtitle-",dir=str(out)))
    except OSError as exc: raise PipelineError("Could not create output workspace.") from exc
    all_cues=[]; languages=[]; failures=[]
    segmentation_stats={"word_timed_segments":0,"segment_level_fallbacks":0}
    for chunk in chunks:
        audio=work/f"audio-{chunk.index:04}.wav"
        try:
            extract(ffmpeg,source,media.audio_index,chunk,audio,args.ffmpeg_timeout)
            segments,info=model.transcribe(str(audio),language=args.language,beam_size=args.beam_size,
                condition_on_previous_text=False,vad_filter=True,word_timestamps=word_timestamps)
            if word_timestamps:
                chunk_cues, stats = cues_from_word_timestamps(
                    segments, chunk, media.duration, max_duration=max_cue_duration,
                    max_cpl=max_cpl, max_lines=max_lines, max_cps=max_cps, max_gap=max_word_gap)
                all_cues.extend(chunk_cues)
                for key, value in stats.items(): segmentation_stats[key] += value
            else:
                all_cues.extend(cues_from(segments,chunk,media.duration))
                segmentation_stats["segment_level_fallbacks"] += 1
            record={"chunk":chunk.index}; language=getattr(info,"language",None)
            if isinstance(language,str) and language: record["language"]=language
            prob=getattr(info,"language_probability",None)
            if isinstance(prob,(int,float)) and math.isfinite(prob): record["engine_language_probability"]=max(0,min(1,prob))
            languages.append(record); all_cues.extend(cues_from(segments,chunk,media.duration))
        except Exception as exc: failures.append({"chunk":chunk.index,"error":f"{type(exc).__name__}: {str(exc)[:300]}"})
        finally:
            try: audio.unlink(missing_ok=True)
            except OSError: pass
    final,removed=reconcile(all_cues,chunks)
    status="success" if final and not failures else "partial" if final else "failed"
    report={"schema":"anime-subtitle.pipeline-report.v1","version":"0.1.0","status":status,
      "input":{"filename":source.name,"duration_seconds":round(media.duration,3),"format":media.format,
               "audio_codec":media.audio_codec,"audio_stream_index":media.audio_index},
      "processing":{"engine":"faster-whisper","model":Path(args.model_dir).name,"device":"cpu","compute_type":"int8",
        "language_override":args.language,"chunk_count":len(chunks),"completed_chunks":len(chunks)-len(failures),
        "failed_chunks":failures,"boundary_duplicates_removed":removed,"languages_by_chunk":languages,
        "word_timestamps_requested":word_timestamps,"cue_segmentation":segmentation_stats,
        "segmentation_limits":{"max_cue_duration_seconds":max_cue_duration,"max_characters_per_line":max_cpl,
          "max_lines":max_lines,"max_characters_per_second":max_cps,"max_inter_word_gap_seconds":max_word_gap},
        "network_transfer":False,"package_installation":False,"model_download":False},
      "output":{"format":args.format,"cue_count":len(final)},
      "limitations":["Engine confidence is not proof of transcript correctness.",
        "Diarization, OCR, sound-event analysis, translation and visual sync are not in this stage.",
        "Only exact-text, high-overlap chunk duplicates are reconciled."]}
    if final:
        name="subtitles.srt" if args.format=="srt" else "subtitles.vtt"
        write_new(work/name,render(final,args.format)); report["output"]["subtitle_file"]=name
    report["output"].update(report_file="report.json",directory=str(work))
    write_new(work/"report.json",json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    return report

def parser() -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(description="Local video-to-SRT/VTT using existing tools and model files.")
    p.add_argument("--input",required=True,help="Exact user-selected local video/audio file.")
    p.add_argument("--output-dir",required=True,help="Existing user-selected output directory.")
    p.add_argument("--model-dir",required=True,help="Existing local Faster-Whisper CTranslate2 model.")
    p.add_argument("--ffmpeg"); p.add_argument("--ffprobe")
    p.add_argument("--format",choices=("srt","vtt"),default="srt")
    p.add_argument("--language",help="Optional language code; omit for per-chunk detection.")
    p.add_argument("--chunk-seconds",type=float,default=300)
    p.add_argument("--overlap-seconds",type=float,default=3)
    p.add_argument("--max-duration",type=float,default=21600)
    p.add_argument("--ffmpeg-timeout",type=float,default=900)
    p.add_argument("--cpu-threads",type=int,default=max(1,min(4,os.cpu_count() or 1)))
    p.add_argument("--beam-size",type=int,default=5)
    p.add_argument("--word-timestamps",action=argparse.BooleanOptionalAction,default=True,
        help="Use genuine model word times for cue segmentation (fallback to segment times when absent).")
    p.add_argument("--max-cue-duration",type=float,default=6.0)
    p.add_argument("--max-cpl",type=int,default=42,help="Generic baseline; select a locale-specific value when known.")
    p.add_argument("--max-lines",type=int,default=2)
    p.add_argument("--max-cps",type=float,default=None,help="Optional locale-specific reading-speed limit.")
    p.add_argument("--max-word-gap",type=float,default=0.8)
    return p

def main(argv: Sequence[str]|None=None) -> int:
    args=parser().parse_args(argv)
    if not 1<=args.cpu_threads<=64 or not 1<=args.beam_size<=10: raise SystemExit("CPU threads must be 1–64; beam size 1–10.")
    if not 0<args.ffmpeg_timeout<=3600: raise SystemExit("FFmpeg timeout must be 1–3,600 seconds.")
    try:
        result=run(args); print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0 if result["status"]=="success" else 3 if result["status"]=="partial" else 2
    except PipelineError as exc:
        print(json.dumps({"status":"blocked","error":str(exc)},ensure_ascii=False,indent=2),file=sys.stderr)
        return 2

if __name__=="__main__": raise SystemExit(main())
