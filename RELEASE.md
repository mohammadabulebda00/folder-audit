**[Download FolderAudit.exe for Windows x64](https://github.com/mohammadabulebda00/folder-audit/releases/download/v0.3.0/FolderAudit.exe)** · [SHA-256](https://github.com/mohammadabulebda00/folder-audit/releases/download/v0.3.0/SHA256SUMS.txt)

Close any running copy, then replace the old EXE. No Python installation is needed. This build is unsigned.

## What's new

Undo checks the original directory, relative paths and file fingerprints. The new journal records each move as it happens. Similar photos shows up to 50 pairs for review. Only exact duplicates qualify for moving.

Keep each review folder with its journal. Older JSON logs have no fingerprints and need manual recovery. Never mix old review folders with new ones.

## ما الجديد

يتحقق التراجع من المجلد الأصلي ومسارات الملفات وبصماتها. يسجّل التطبيق كل عملية نقل، ويعرض حتى 50 زوجًا من الصور المتشابهة للمراجعة فقط. يقتصر النقل على النسخ المتطابقة تمامًا.

احتفظ بمجلد المراجعة وسجلّه معًا. تتطلب سجلات JSON القديمة استعادة يدوية لأنها لا تحتوي على بصمات.

**التثبيت** أغلق النسخة السابقة ثم استبدل الملف التنفيذي. لا تحتاج إلى تثبيت Python. الملف غير موقّع رقميًا.

## Verification

Tested on Windows using the packaged executable. Arabic window, exact duplicates, similar images, file transfer and recovery with a content check.

Compare this PowerShell result with `SHA256SUMS.txt` before running the file.

```powershell
Get-FileHash .\FolderAudit.exe -Algorithm SHA256
```

[Source changes](https://github.com/mohammadabulebda00/folder-audit/compare/v0.2.0...v0.3.0)
