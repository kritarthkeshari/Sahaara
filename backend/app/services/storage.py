"""Where prescription files are kept.

Files are addressed by a *key* (for example "prescriptions/<id>.jpg"), never by
a public URL. Locally they're saved under `upload_dir` (gitignored). Production
will use a private Cloudflare R2 bucket with the same save/read interface, so
the rest of the code doesn't change.
"""

from pathlib import Path

from app.config import get_settings


class LocalFileStore:
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir).resolve()

    def _path(self, key: str) -> Path:
        path = (self.base_dir / key).resolve()
        # Refuse keys like "../../etc/passwd" that would escape the folder.
        if not path.is_relative_to(self.base_dir):
            raise ValueError(f"invalid storage key: {key!r}")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()


def get_store() -> LocalFileStore:
    return LocalFileStore(get_settings().upload_dir)
