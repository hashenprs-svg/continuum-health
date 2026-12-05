"""Apply Release 3 wording checks to the application, not the separate website."""
from pathlib import Path
import check_text

original = check_text.files

def app_files():
    for name in original():
        relative = Path(name).relative_to(check_text.ROOT)
        if relative.parts[0] not in {'website', 'CONTINUUM-public', '.continuum-runtime'}:
            yield name

check_text.files = app_files
if __name__ == '__main__':
    raise SystemExit(check_text.main())
