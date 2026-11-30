"""Read-only evidence inventory. Never activates a model or claims runtime validation."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TASKS={"image_generated":"image","synthetic_voice":"voice","face_manipulation":"face","video_manipulation":"video"}

def main():
    for task,short in TASKS.items():
        candidates=[]
        for p in sorted((ROOT/"models/media-neural").glob(task+"-*/report.json")):
            try:
                m=json.loads(p.read_text());weights=p.parent/"weights.safetensors"
                if m.get("task")!=task:continue
                candidates.append({"run":p.parent.name,"weightsPresent":weights.is_file(),"fixture":m.get("fixture"),
                    "historicalGate":m.get("minimumResearchGate"),"testAccuracy":m.get("test",{}).get("accuracy")})
            except (OSError,ValueError):candidates.append({"run":p.parent.name,"error":"Unreadable report"})
        reg=ROOT/"models/media-auth"/("neural-"+short)
        pointer=reg/(short+"-neural.active")
        bundles=[p.parent.name for p in sorted(reg.glob("*/metadata.json"))]
        print(json.dumps({"task":task,"candidates":candidates,"bundleDirectories":bundles,
              "activePointer":pointer.read_text().strip() if pointer.is_file() else None},indent=2))
    print("Inventory only. Independent metrics, bundle hashes, enabled API parity, latency and data permissions require separate verification.")
if __name__=="__main__":main()
