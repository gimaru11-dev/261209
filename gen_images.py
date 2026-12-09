"""제안서용 AI 이미지 생성.

- .env 의 OPENAI_API_KEY · OPENAI_IMAGE_MODEL 사용 (키는 출력하지 않음)
- style.md 의 '공통 스타일' 블록을 모든 프롬프트 앞에 붙임
- 결과: assets/ai_cover.jpg · ai_about.jpg · ai_closing.jpg

사용: py gen_images.py            (v1 3장: cover · about · closing)
      py gen_images.py cover      (하나만 다시)
      py gen_images.py hero process_a process_b workshop   (v2 웜 베이지)
"""
import base64
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "assets"
QUALITY = "medium"

IMAGES = {
    "cover": {
        "file": "ai_cover.jpg",
        "size": "1536x1024",
        "prompt": (
            "A wide view of a bright, airy premium department store floor in the morning before opening: "
            "curated fashion, beauty and living goods displayed on minimal white plinths and low black shelves, "
            "a gentle curved walkway leading the eye into the space, glass and pale stone surfaces, "
            "a few softly blurred shoppers in the far distance, quiet and sophisticated atmosphere."
        ),
    },
    "about": {
        "file": "ai_about.jpg",
        "size": "1024x1536",
        "prompt": (
            "A vertical close-up of a curated retail display: a neatly arranged gift selection of a knit scarf, "
            "a leather bag, a candle and gourmet food jars on a light wooden table, behind it a staff member's hands "
            "(face not visible) adjusting the arrangement, a smartphone nearby showing an abstract shopping app screen "
            "with no readable text, connecting in-store and online shopping."
        ),
    },
    "closing": {
        "file": "ai_closing.jpg",
        "size": "1536x1024",
        "prompt": (
            "A modern corporate training room inside an office: a long white table with laptops, notebooks and "
            "coffee cups, a large blank screen on the wall glowing softly, chairs slightly pulled out as if a workshop "
            "just ended, large windows with soft daylight, plants, calm and focused collaborative mood, "
            "no people in the frame."
        ),
    },
    # ── v2 웜 베이지 (style.md '공통 스타일 v2') ──
    "hero": {
        "file": "ai_hero_blur.jpg",
        "size": "1536x1024",
        "style": "v2",
        "prompt": (
            "An abstract, completely out-of-focus background: soft flowing gradients of warm taupe, mocha and cream "
            "light, like sunlight diffused through sheer linen curtains, smooth and dreamy, deeper brown toward the "
            "top and edges, a light cream glow across the middle, no objects, no shapes, no people."
        ),
    },
    "process_a": {
        "file": "ai_process_a.jpg",
        "size": "1024x1024",
        "style": "v2",
        "prompt": (
            "Close-up of a person's hands typing on a silver laptop on a light oak desk, warm morning light from a "
            "window, a cream ceramic coffee cup and a linen-covered notebook nearby, the laptop screen softly blurred "
            "and unreadable, face not visible."
        ),
    },
    "process_b": {
        "file": "ai_process_b.jpg",
        "size": "1024x1024",
        "style": "v2",
        "prompt": (
            "Close-up of hands arranging blank cream sticky notes on a light wooden table next to a tablet showing "
            "soft abstract colored bar shapes with no readable text, a pen and a small plant, warm diffused light, "
            "planning a workshop, face not visible."
        ),
    },
    "workshop": {
        "file": "ai_workshop.jpg",
        "size": "1536x1024",
        "style": "v2",
        "prompt": (
            "A small corporate workshop seen from behind: five people, backs only and faces not visible, sitting at a "
            "long light-wood table with laptops, looking toward a large softly glowing blank screen, warm beige room "
            "with sheer linen curtains and plants, calm and focused collaborative atmosphere."
        ),
    },
}


def load_env(path: Path) -> dict:
    vals = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Z_]+)\s*=\s*(.*)$", line)
        if m:
            vals[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return vals


def load_style(path: Path, version: str = "v1") -> str:
    text = path.read_text(encoding="utf-8")
    if version == "v1":
        m = re.search(r"## 공통 스타일\s*```\s*(.+?)\s*```", text, re.S)
    else:
        m = re.search(rf"```{version}\s*(.+?)\s*```", text, re.S)
    if not m:
        sys.exit(f"style.md에서 공통 스타일({version}) 코드 블록을 찾지 못했습니다.")
    return " ".join(m.group(1).split())


def redact(s: str) -> str:
    return re.sub(r"sk-[A-Za-z0-9_\-\*]+", "sk-[REDACTED]", s)


def generate(key: str, model: str, prompt: str, size: str) -> tuple[bytes, dict]:
    body = json.dumps({
        "model": model,
        "prompt": prompt,
        "size": size,
        "quality": QUALITY,
        "output_format": "jpeg",
        "n": 1,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/images/generations",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.loads(r.read().decode("utf-8"))
    return base64.b64decode(data["data"][0]["b64_json"]), data.get("usage", {})


def main() -> None:
    env = load_env(ROOT / ".env")
    key, model = env.get("OPENAI_API_KEY", ""), env.get("OPENAI_IMAGE_MODEL", "")
    if not key:
        sys.exit(".env의 OPENAI_API_KEY가 비어 있습니다.")
    if not model:
        sys.exit(".env의 OPENAI_IMAGE_MODEL이 비어 있습니다.")
    styles = {v: load_style(ROOT / "style.md", v) for v in ("v1", "v2")}
    OUT_DIR.mkdir(exist_ok=True)

    names = sys.argv[1:] or [n for n, s in IMAGES.items() if s.get("style", "v1") == "v1"]
    print(f"model: {model} · quality: {QUALITY}")
    failed = 0
    for name in names:
        spec = IMAGES.get(name)
        if not spec:
            print(f"[{name}] 알 수 없는 이름 (cover · about · closing 중 하나)")
            failed += 1
            continue
        out = OUT_DIR / spec["file"]
        print(f"[{name}] {spec['size']} 생성 중...", flush=True)
        try:
            style = styles[spec.get("style", "v1")]
            img, usage = generate(key, model, f"{style} {spec['prompt']}", spec["size"])
        except urllib.error.HTTPError as e:
            print(f"[{name}] 실패 HTTP {e.code}: {redact(e.read().decode('utf-8', 'replace'))}")
            failed += 1
            continue
        except Exception as e:  # 네트워크 등
            print(f"[{name}] 실패: {redact(str(e))}")
            failed += 1
            continue
        out.write_bytes(img)
        print(f"[{name}] 저장 {out.relative_to(ROOT)} ({len(img):,} bytes) · tokens {usage.get('total_tokens', '?')}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
