# `drive` command reference (Google Drive)

Generated from `drive --help` by `scripts/gen_command_docs.py`. Do not edit by hand.

## `drive access`

```text
Usage: drive access [OPTIONS] FILE

  Show who can open a file or folder. Example: drive access report.pdf

Options:
  --help  Show this message and exit.
```

## `drive copy`

```text
Usage: drive copy [OPTIONS] FILE

  Make a copy of a file. Example: drive copy 'Invoice template' --name 'Invoice 12'

Options:
  --name TEXT    Name of the copy.
  --folder TEXT  Folder for the copy (id, link or name).
  --help         Show this message and exit.
```

## `drive delete`

```text
Usage: drive delete [OPTIONS] FILES...

  Move files or folders (with everything inside) to the trash; Drive keeps them 30 days. Never
  deletes permanently. Example: drive delete 'Old draft.docx'

Options:
  --help  Show this message and exit.
```

## `drive download`

```text
Usage: drive download [OPTIONS] FILES...

  Download files. Google Docs, Sheets and Slides are saved as Word, Excel and PowerPoint unless --as
  says otherwise. Example: drive download 'Budget 2026' --as pdf

Options:
  --as [csv|docx|md|pdf|png|pptx|txt|xlsx]
                                  Format for Google files only.
  --out TEXT                      Destination folder (default: data/drive/downloads).
  --help                          Show this message and exit.
```

## `drive info`

```text
Usage: drive info [OPTIONS] FILE

  Details of one file or folder. Example: drive info 'Budget 2026'

Options:
  --help  Show this message and exit.
```

## `drive list`

```text
Usage: drive list [OPTIONS]

  List or search files, newest first. Example: drive list --name invoice --type pdf

Options:
  --folder TEXT                   Only files directly inside this folder (id, link, name, or root).
  --name TEXT                     File name contains this.
  --text TEXT                     File content or name contains this (Google orders the results).
  --type [audio|document|folder|image|pdf|presentation|spreadsheet|video]
  --since TEXT                    Changed on or after this ISO date (UTC if naive).
  --shared-with-me                Only files other people shared with the owner.
  --trashed                       Look in the trash instead.
  --limit INTEGER RANGE           [default: 20; 1<=x<=5000]
  --help                          Show this message and exit.
```

## `drive login`

```text
Usage: drive login [OPTIONS]

  Sign in to Google Drive in the browser (the owner does this once). Example: drive login --client
  client_secret.json

Options:
  --client TEXT      Google OAuth client file (Desktop app type).  [required]
  --timeout INTEGER  Seconds to wait for the browser sign-in.  [default: 300]
  --help             Show this message and exit.
```

## `drive mkdir`

```text
Usage: drive mkdir [OPTIONS] NAME

  Create a folder. Example: drive mkdir Reports --folder Work

Options:
  --folder TEXT  Parent folder (id, link or name; default: My Drive).
  --help         Show this message and exit.
```

## `drive move`

```text
Usage: drive move [OPTIONS] FILE

  Move a file or folder into another folder. Example: drive move report.pdf --to Reports

Options:
  --to TEXT  Destination folder (id, link, name, or root).  [required]
  --help     Show this message and exit.
```

## `drive ocr`

```text
Usage: drive ocr [OPTIONS] PATHS...

  Read the text in local PDFs and pictures (scans, photos), in Hindi, Marathi, English and more. A
  folder means every PDF and picture directly in it. Pages go to the owner's Google Drive as
  temporary files and are deleted at once. Example: drive ocr scan.pdf --pages 1-5 --out ./text

Options:
  --pages TEXT             PDF pages, for example 1-5,8,10- (default: all).
  --mode [auto|ocr|text]   auto: use a PDF's own text only where it is healthy English, else OCR.
                           ocr: always OCR. text: only the PDF's own text, sends nothing to Google.
                           [default: auto]
  --lang TEXT              Language hint such as hi, mr or en. Normally not needed.
  --columns INTEGER RANGE  Newspaper or magazine columns across the picture (two facing pages of 2
                           columns = 4). Use it when lines of neighbouring columns come out mixed.
                           [default: 1; 1<=x<=8]
  --dpi INTEGER RANGE      Sharpness of PDF pages.  [default: 300; 72<=x<=600]
  --out TEXT               Save each result as a .txt file in this folder and leave the text out of
                           the JSON (best for long documents).
  --help                   Show this message and exit.
```

## `drive rename`

```text
Usage: drive rename [OPTIONS] FILE NAME

  Rename a file or folder. Example: drive rename 'Old name.pdf' 'New name.pdf'

Options:
  --help  Show this message and exit.
```

## `drive replace`

```text
Usage: drive replace [OPTIONS] FILE PATH

  Replace a Drive file's content with a local file; its id, link and sharing stay the same. Example:
  drive replace 1AbCdEfGhIjKlMnOp report.pdf

Options:
  --help  Show this message and exit.
```

## `drive restore`

```text
Usage: drive restore [OPTIONS] FILE

  Bring a file or folder back from the trash. Example: drive restore 'Old draft.docx'

Options:
  --help  Show this message and exit.
```

## `drive share`

```text
Usage: drive share [OPTIONS] FILE

  Give people access to a file or folder. --anyone lets everybody who has the link open it. No email
  is sent unless --notify. Example: drive share report.pdf --with ravi@example.com

Options:
  --with TEXT                     Email address (repeat for several people).
  --anyone                        Everybody with the link.
  --role [reader|commenter|writer]
                                  [default: reader]
  --notify                        Let Google email the people you add.
  --help                          Show this message and exit.
```

## `drive status`

```text
Usage: drive status [OPTIONS]

  Check the Drive sign-in, its access level and storage (never fails). Example: drive status

Options:
  --help  Show this message and exit.
```

## `drive text`

```text
Usage: drive text [OPTIONS] FILE

  Print the text of a Google Doc, Sheet (first tab, CSV), Slides or plain text file. Example: drive
  text 'Meeting notes'

Options:
  --max-chars INTEGER RANGE  [default: 50000; x>=1]
  --help                     Show this message and exit.
```

## `drive unshare`

```text
Usage: drive unshare [OPTIONS] FILE

  Take access away again. Example: drive unshare report.pdf --with ravi@example.com

Options:
  --with TEXT  Email address (repeat for several people).
  --anyone     Turn off access for everybody with the link.
  --help       Show this message and exit.
```

## `drive upload`

```text
Usage: drive upload [OPTIONS] PATHS...

  Upload files. Always makes new files, even if the name exists. If a big upload is cut off, run the
  same command again to continue it. Example: drive upload report.pdf --folder Reports

Options:
  --folder TEXT  Destination folder (id, link or name; default: My Drive).
  --name TEXT    Name in Drive (one file only).
  --convert      Turn Word, Excel, PowerPoint, text or CSV into a Google file.
  --help         Show this message and exit.
```
