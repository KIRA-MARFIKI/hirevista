"""Upload ONLY the trained spaCy NER model (`model-best`) to a private Hugging Face model repo."""

from pathlib import Path
import os
import sys

from dotenv import load_dotenv
from huggingface_hub import HfApi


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
    if not MODEL_DIR.is_dir():
        sys.exit(f"ERROR: Direktori model tidak ditemukan: {MODEL_DIR}")

    api = HfApi(token=token)

    print(f"Memastikan private model repo tersedia: {repo_id}")
    api.create_repo(
        repo_id=repo_id,
        repo_type="model",
        private=True,
        exist_ok=True,
    )

    print(f"Mengunggah folder model dari {MODEL_DIR} ke {repo_id} ...")
    commit_info = api.upload_folder(
        folder_path=str(MODEL_DIR),
        repo_id=repo_id,
        repo_type="model",
        commit_message="Upload spaCy NER model-best",
    )
    print(f"Selesai. Commit URL: {commit_info.commit_url}")


if __name__ == "__main__":
    main()
