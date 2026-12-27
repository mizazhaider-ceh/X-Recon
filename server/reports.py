"""The folder with saved reports."""

import re
from pathlib import Path

# Reports hold text from strangers' servers. `sandbox` without `allow-scripts`
# keeps every script in them dead, also in reports made by older versions.
REPORT_HEADERS = {
    "Content-Security-Policy": (
        "sandbox allow-popups allow-popups-to-escape-sandbox; default-src 'none'; style-src 'unsafe-inline'; "
        "img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
}
_NAME = re.compile(r"[\w-][\w.-]*\.(?:html|json|txt)")
_MEDIA_TYPES = {".html": "text/html; charset=utf-8", ".json": "application/json", ".txt": "text/plain; charset=utf-8"}
# kind_target_date_time[_ending].extension
_WITH_TARGET = re.compile(r"[a-z]+_(.+)_\d{8}_\d{6}(?:_[0-9a-f]+)?\.\w+")


class ReportStore:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path | None:
        """The file of a report, or None when there is no such report."""
        path = self.folder / name
        if not _NAME.fullmatch(name) or path.is_symlink() or not path.is_file():
            return None
        return path

    @staticmethod
    def media_type(path: Path) -> str:
        return _MEDIA_TYPES[path.suffix]

    def list(self) -> list[dict]:
        """All reports, newest first."""
        reports = []
        for entry in self.folder.iterdir():
            if self.path(entry.name):
                try:
                    info = entry.stat()
                except FileNotFoundError:
                    continue
                reports.append({"name": entry.name, "size": info.st_size, "modified": info.st_mtime})
        return sorted(reports, key=lambda report: report["modified"], reverse=True)

    def counts(self) -> dict:
        names = [report["name"] for report in self.list()]
        targets = set()
        for name in names:
            match = _WITH_TARGET.fullmatch(name)
            if match and not name.startswith(("cve_", "wordlist_")):
                # Older versions put http:// and the port in the name of directory reports
                targets.add(re.sub(r"^https?_+|_\d{1,5}$", "", match[1]))
        return {"reports": len(names), "targets": len(targets)}
