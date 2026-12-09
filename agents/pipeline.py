"""Workflow steps. Each function is one step of a GitHub Actions job, so the
Actions UI (and the dashboard) shows exactly which agent is working.

plan      Supervisor + Topic Scout: fill backlog, claim lessons, assign design lanes
script    Scriptwriter
hook      Hook Specialist
art       Art Director
render    Video Producer
qa        Video QA
revise    QA feedback loop: rewrite / redesign / re-voice, re-render, re-check (bounded)
finalize  package the approved reel + a small result file for the collect job
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import zlib
from pathlib import Path

from engine import design as D

from . import art_director, hook_specialist, scriptwriter, store, topic_scout, video_producer, video_qa
from . import curriculum as C
from .events import agent


def work(lesson_id: str) -> Path:
    p = store.OUT / "lessons" / lesson_id
    p.mkdir(parents=True, exist_ok=True)
    return p


def _load(lesson_id: str, name: str):
    return store.read_json(work(lesson_id) / f"{name}.json")


def _save(lesson_id: str, name: str, data) -> None:
    store.write_json(work(lesson_id) / f"{name}.json", data)


def history(name: str) -> list:
    return store.read_json(store.STATE / f"{name}.json", [])


def ready_count() -> int:
    return len(list((store.STATE / "ready").glob("*.json")))


def gh_output(**kv) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    lines = [f"{k}={v if isinstance(v, str) else json.dumps(v)}" for k, v in kv.items()]
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def plan(count: int | None = None) -> list[str]:
    cfg = store.config()
    with agent("supervisor", "pre-flight") as sup:
        have = ready_count()
        want = count if count is not None else max(0, cfg["buffer"]["target_ready_reels"] - have)
        want = min(want, cfg["buffer"]["max_reels_per_produce_run"])
        keys = [k for k in ("GROQ_API_KEY", "NVIDIA_API_KEY", "CLOUDFLARE_API_TOKEN", "MISTRAL_API_KEY",
                            "SAMBANOVA_API_KEY", "GEMINI_API_KEY", "ZAI_API_KEY", "OPENROUTER_API_KEY",
                            "GITHUB_MODELS_TOKEN", "GITHUB_TOKEN", "HF_TOKEN") if os.environ.get(k)]
        sup.decide("buffer", {"ready": have, "target": cfg["buffer"]["target_ready_reels"], "to_make": want})
        sup.decide("model_credentials", keys)
        if not keys and os.environ.get("AGENT_LLM") != "fake":
            raise RuntimeError("No model credentials: set GROQ_API_KEY and grant models: read")
        sup.log(f"buffer {have} ready, target {cfg['buffer']['target_ready_reels']} - making {want}")
    if want == 0:
        gh_output(matrix={"lesson": []}, count=0)
        return []
    scout = topic_scout.ensure_backlog(max(cfg["buffer"]["min_backlog_lessons"], want))
    dom, q = scout["domain"], scout["queue"][:want]
    course = C.load_course(dom["slug"])
    lanes = D.allocate_lanes(len(q), history("design_history"), seed=store.run_id() + store.stamp())
    ids = []
    with agent("supervisor", "hand-off") as sup:
        for lesson, lane in zip(q, lanes):
            C.claim(lesson["id"])
            _save(lesson["id"], "lesson", {"lesson": lesson, "pos": C.position(lesson), "course_title": course["title"],
                                           "lane": lane, "seed": f"{lesson['id']}:{store.run_id()}"})
            ids.append(lesson["id"])
        sup.decide("claimed", [l["title"] for l in q])
        sup.log(f"claimed {len(ids)} lessons from {dom['title']}")
    gh_output(matrix={"lesson": ids}, count=len(ids))
    return ids


def step_script(lesson_id: str, feedback: str = "") -> dict:
    L = _load(lesson_id, "lesson")
    with agent("scriptwriter", L["lesson"]["title"]) as run:
        data = scriptwriter.write(L["lesson"], L["pos"], L["course_title"], run, feedback)
    _save(lesson_id, "script", data)
    return data


def step_hook(lesson_id: str) -> dict:
    L, script = _load(lesson_id, "lesson"), _load(lesson_id, "script")
    with agent("hook_specialist", L["lesson"]["title"]) as run:
        hook = hook_specialist.write(L["lesson"], script, history("hook_history"), run)
    _save(lesson_id, "hook", hook)
    return hook


def step_art(lesson_id: str, feedback: str = "") -> dict:
    L, script, hook = _load(lesson_id, "lesson"), _load(lesson_id, "script"), _load(lesson_id, "hook")
    cfg = store.config()
    with agent("art_director", L["lesson"]["title"]) as run:
        art = art_director.direct(L["lesson"], [hook] + script["scenes"], L["lane"], history("design_history"),
                                  L["seed"], run, feedback, cfg["qa"]["min_contrast"],
                                  script.get("format", ""), script.get("device", ""),
                                  cfg.get("art", {}).get("max_images_per_reel", 6))
        art["scene_files"] = illustrate(lesson_id, art, cfg, run)
    _save(lesson_id, "art", art)
    return art


def illustrate(lesson_id: str, art: dict, cfg: dict, run) -> list:
    """Draw each planned illustration with the free image chain; a miss leaves that scene on the design background."""
    from engine import imagegen
    files, made, used = [], 0, set()
    if not cfg.get("art", {}).get("enabled", True):
        return [None] * len(art["scene_plan"])
    for i, sp in enumerate(art["scene_plan"]):
        if not sp["art"]:
            files.append(None)
            continue
        out = work(lesson_id) / "art" / f"scene_{i:02d}.jpg"
        got = imagegen.generate(f"{sp['art']}. Setting: {art['world']}", out,
                                seed=zlib.crc32(f"{lesson_id}:{i}".encode()) % 100000, log=run.log)
        files.append(str(out) if got else None)
        if got:
            made += 1
            used.add(f"{got['provider']}:{got['model']}")
    run.decide("illustrations", {"made": made, "planned": sum(bool(x["art"]) for x in art["scene_plan"]),
                                 "models": sorted(used)})
    run.log(f"illustrations: {made} drawn" + (f" with {', '.join(sorted(used))}" if used else " (no free image provider answered; design backgrounds used)"))
    return files


def step_render(lesson_id: str, use_tts: bool = True, voice: str | None = None) -> dict:
    L = _load(lesson_id, "lesson")
    cfg = store.config()
    voices = cfg["models"]["tts"]["voices"]
    voice = voice or voices[0]
    plan_ = video_producer.assemble(L["lesson"], L["pos"], L["course_title"], _load(lesson_id, "hook"),
                                    _load(lesson_id, "script"), _load(lesson_id, "art"), voice)
    _save(lesson_id, "plan", plan_)
    with agent("video_producer", L["lesson"]["title"]) as run:
        meta = video_producer.produce(plan_, work(lesson_id) / "render", cfg, run, use_tts)
    _save(lesson_id, "render_meta", meta)
    return meta


def step_qa(lesson_id: str, use_asr: bool = True, use_vision: bool = True) -> dict:
    L = _load(lesson_id, "lesson")
    with agent("video_qa", L["lesson"]["title"]) as run:
        rep = video_qa.review(_load(lesson_id, "render_meta"), _load(lesson_id, "plan"), store.config(),
                              work(lesson_id), run, use_asr, use_vision)
    _save(lesson_id, "qa", rep)
    return rep


def step_revise(lesson_id: str, use_tts: bool = True, use_asr: bool = True, use_vision: bool = True) -> dict:
    cfg = store.config()
    rep = _load(lesson_id, "qa")
    voices = cfg["models"]["tts"]["voices"]
    voice = _load(lesson_id, "plan")["voice"]
    for attempt in range(cfg["qa"]["max_revisions"]):
        if rep["approved"]:
            break
        cats, fb = set(rep["categories"]), rep["feedback"]
        with agent("supervisor", f"revision {attempt + 1}") as sup:
            sup.log(f"QA rejected ({', '.join(sorted(cats))}); routing feedback")
            sup.decide("revision", {"attempt": attempt + 1, "categories": sorted(cats)})
        if cats & {"text", "script"}:
            step_script(lesson_id, fb + " Shorten on-screen text where it overflowed.")
            step_art(lesson_id, fb)
        if "audio" in cats:
            voice = voices[(voices.index(voice) + 1) % len(voices)] if voice in voices else voices[0]
        step_render(lesson_id, use_tts, voice)
        rep = step_qa(lesson_id, use_asr, use_vision)
    return rep


def finalize(lesson_id: str) -> dict:
    L, rep = _load(lesson_id, "lesson"), _load(lesson_id, "qa")
    pkg = store.OUT / "package" / lesson_id
    result = {"lesson_id": lesson_id, "title": L["lesson"]["title"], "domain": L["lesson"]["domain"],
              "approved": rep["approved"], "run_id": store.run_id(), "finished": store.stamp()}
    if rep["approved"]:
        pkg.mkdir(parents=True, exist_ok=True)
        script, art, hook = _load(lesson_id, "script"), _load(lesson_id, "art"), _load(lesson_id, "hook")
        render_dir = work(lesson_id) / "render"
        shutil.copy(render_dir / "reel.mp4", pkg / "reel.mp4")
        shutil.copy(render_dir / "cover.jpg", pkg / "cover.jpg")
        first = hook.get("meta", {}).get("cover_title", "")
        caption = (first + "\n\n" if first else "") + script["caption"].strip() + "\n\n" + \
            " ".join("#" + h for h in script["hashtags"])
        (pkg / "caption.txt").write_text(caption, encoding="utf-8")
        shutil.copy(work(lesson_id) / "qa_report.json", pkg / "qa_report.json")
        shutil.copy(work(lesson_id) / "plan.json", pkg / "plan.json")
        result.update(sha256=hashlib.sha256((pkg / "reel.mp4").read_bytes()).hexdigest(),
                      artifact=f"reel-{lesson_id}", fingerprint=art["fingerprint"],
                      hook={"spoken": hook["narration"], **hook.get("meta", {})},
                      caption_preview=caption[:160], series_label=_load(lesson_id, "plan")["series_label"])
    store.write_json(store.OUT / "results" / f"{lesson_id}.json", result)
    return result
