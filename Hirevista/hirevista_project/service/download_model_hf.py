"""Download the trained spaCy NER model (`model-best`) from a private Hugging Face model repo."""

from pathlib import Path
import os
import sys

from dotenv import load_dotenv
from huggingface_hub import snapshot_download


SERVICE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SERVICE_DIR.parent
ENV_PATH = PROJECT_DIR / ".env"
MODEL_DIR = SERVICE_DIR / "models" / "output_model" / "model-best"


def main() -> None:
    load_dotenv(ENV_PATH)

    token = os.getenv("HUGGINGFACE_API_KEY")
    repo_id = os.getenv("HF_REPO_ID")

    if not token:
        sys.exit("ERROR: HUGGINGFACE_API_KEY tidak ditemukan di hirevista_project/.env")
    if not repo_id:
        sys.exit("ERROR: HF_REPO_ID tidak ditemukan di hirevista_project/.env (format: username/repo-name)")

    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Mengunduh model dari {repo_id} ke {MODEL_DIR} ...")
    local_path = snapshot_download(
        repo_id=repo_id,
        repo_type="model",
        local_dir=str(MODEL_DIR),
        token=token,
    )

    if not (MODEL_DIR / "config.cfg").is_file() or not (MODEL_DIR / "meta.json").is_file():
        sys.exit(f"WARNING: Unduhan selesai ke {local_path}, tetapi config.cfg/meta.json tidak ditemukan.")

    print(f"Selesai. Model spaCy siap digunakan di: {local_path}")


if __name__ == "__main__":
    main()
