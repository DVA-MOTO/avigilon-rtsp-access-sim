from __future__ import annotations
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS_SRC = ROOT / "docs"
WEB_DOCS = ROOT / "website" / "docs"


def load_safe_md(filename: str) -> str:
    path = DOCS_SRC / filename
    if not path.is_file():
        return ""
    raw = path.read_text(encoding="utf-8", errors="replace")
    # Strip top H1 title so it nests cleanly under the MDX page H1
    lines = raw.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    out: list[str] = []
    in_fence = False
    for ln in lines:
        if ln.strip().startswith(("```", "~~~")):
            in_fence = not in_fence
            out.append(ln)
            continue
        if not in_fence:
            ln = ln.replace("{", "&#123;").replace("}", "&#125;")
            ln = re.sub(r"<(?!/?(?:br|strong|code|em|a|p|ul|ol|li)\b)", "&lt;", ln)
        out.append(ln)
    return "\n".join(out).strip()


def patch_mermaid_and_append(mdx_rel: str, safe_mermaid: str | None, extra_docs: list[str]) -> None:
    target = WEB_DOCS / mdx_rel
    text = target.read_text(encoding="utf-8")
    if safe_mermaid is not None:
        text = re.sub(r"~~~mermaid[\s\S]*?~~~", f"~~~mermaid\n{safe_mermaid.strip()}\n~~~", text, count=1)
    marker = "\n---\n\n## Detailed Engineering & Operational Reference\n\n"
    if marker in text:
        text = text.split(marker, 1)[0].rstrip()
    appended = "\n\n---\n\n".join(filter(None, (load_safe_md(d) for d in extra_docs)))
    if appended:
        text = text.rstrip() + marker + appended + "\n"
    else:
        text = text.rstrip() + "\n"
    target.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    patch_mermaid_and_append(
        "intro.mdx",
        """flowchart LR
  UI["React Timeline WebUI (:8080)"] <--> API["FastAPI + SQLite WAL"]
  TRAY["AvigilonSimTray.exe (Branded UAC)"] --> API
  API --> FF["FFmpeg (-re -stream_loop -1)"] --> MTX["MediaMTX (:8554 / :8555)"]
  MTX ==> UV["Avigilon Unity Video"]
  MTX ==> AV["Avigilon Alta Cloud Connector"]
  API --> PTS["Circular PTS Scheduler"] ==>|"USB CDC 115200"| PICO["RP2040 Pico + GeeekPi"]
  PICO ==>|"3V3->COM, GP2->O1+O3, GP3->O2+O4"| OPTO["8CH EL814 Optocoupler"]
  OPTO ==> UA["Unity Access (MP1501)"]
  OPTO ==> AA["Alta Access (OP-CR-SDC)"]""",
        [],
    )

    patch_mermaid_and_append(
        "user-guide/hardware-bom-and-wiring.mdx",
        """flowchart TB
  P3V3["Pico 3V3"] --> COM["Octo COM (top)"]
  GP2["Pico GP2 (D0)"] --> IN1["Octo O1"] -.->|"Jumper"| IN3["Octo O3"]
  GP3["Pico GP3 (D1)"] --> IN2["Octo O2"] -.->|"Jumper"| IN4["Octo O4"]
  OGND["Octo GND (bottom)"] ---|"Black"| UGND["Unity Reader GND"]
  OUT1["Octo OUT 01"] ==>|"Green"| UD0["Unity D0"]
  OUT2["Octo OUT 02"] ==>|"White"| UD1["Unity D1"]
  OGND ---|"Black"| AGND["Alta Reader GND"]
  OUT3["Octo OUT 03"] ==>|"Green"| AD0["Alta D0"]
  OUT4["Octo OUT 04"] ==>|"White"| AD1["Alta D1"]""",
        ["HARDWARE_SETUP.md"],
    )

    patch_mermaid_and_append("user-guide/installation-and-quickstart.mdx", None, ["USER_GUIDE.md"])

    patch_mermaid_and_append(
        "user-guide/vms-and-access-integration.mdx",
        """sequenceDiagram
  participant FFmpeg as FFmpeg + MediaMTX
  participant VMS as Unity & Alta Video
  participant Scheduler as Circular PTS Scheduler
  participant Pico as RP2040 + Optocoupler
  participant Panels as Unity & Alta Access
  FFmpeg->>VMS: Constant-GOP H.264 RTP/TCP
  FFmpeg->>Scheduler: Monotonic Loop PTS
  Scheduler->>Pico: WIEGAND ch=1 (pw=100us, pi=2000us)
  Pico->>Panels: Isolated Pulses OUT 01/02 & OUT 03/04""",
        ["VMS_INTEGRATION.md"],
    )

    patch_mermaid_and_append(
        "developer-guide/architecture-overview.mdx",
        """flowchart TD
  SPA["web-ui/ (React 18 + TypeScript)"] <--> API["orchestrator/api/ (FastAPI)"]
  TRAY["orchestrator/tray_app.py"] --> SUP["orchestrator/supervisor/ (WinSW + Branded UAC)"]
  API <--> DB[("SQLite WAL (simulator.db)")]
  API --> MEDIA["FFmpeg Normalizer + MediaMTX Broker"]
  SCHED["orchestrator/scheduler/ (Circular PTS)"] <--> DB
  SCHED --> HW["orchestrator/hardware/ (Codecs + Serial + UF2 Flasher)"]
  HW <--> FW["firmware/card_bridge/ (RP2040 C++17)"]""",
        ["DEVELOPER_ARCHITECTURE.md", "EXTENSION_AND_API_GUIDE.md"],
    )

    patch_mermaid_and_append(
        "developer-guide/rtsp-media-and-pts-engine.mdx",
        """flowchart TD
  T["Tick: prev_pts to curr_pts"] --> W{"curr_pts < prev_pts?"}
  W -->|"No"| N{"prev_pts < T_eff <= curr_pts?"}
  W -->|"Yes (EOF Wrap)"| R{"T_eff > prev_pts OR T_eff <= curr_pts?"}
  N -->|"Yes"| C{"Every N Loops Match?"}
  R -->|"Yes"| C
  C -->|"Yes"| F["Encode 26/34/35/37-Bit Parity & Dispatch USB CDC"]""",
        [],
    )

    patch_mermaid_and_append(
        "developer-guide/watchdog-uac-and-packaging.mdx",
        """flowchart LR
  UI["Un-Elevated AvigilonSimTray.exe"] --> SE["ShellExecuteExW(runas, AvigilonSimTray.exe)"]
  SE --> UAC["Windows UAC: Avigilon Simulator Service Control Manager"]
  UAC --> ADM["Elevated Worker -> WinSW & manual_stop.lock"]""",
        [],
    )

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme = readme.replace("https://DVA-MOTO.github.io/", "https://dva-moto.github.io/")
    readme = readme.replace(
        "`https://dva-moto.github.io/avigilon-rtsp-access-sim/`",
        "**[https://dva-moto.github.io/avigilon-rtsp-access-sim/](https://dva-moto.github.io/avigilon-rtsp-access-sim/)**\n\n**Windows Installer (`v1.0.0`):** **[Download AvigilonSimulator-Setup.exe](https://github.com/DVA-MOTO/avigilon-rtsp-access-sim/releases/tag/v1.0.0)**",
    )
    (ROOT / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    print("Portal Mermaid diagrams & exhaustive local docs synced.")


if __name__ == "__main__":
    main()