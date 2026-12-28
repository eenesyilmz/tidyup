# tidyup

Organizes a messy folder into subfolders by file type. macOS only.
[Türkçe](README.tr.md)

![tidyup menu demo](docs/demo.svg)

- Nothing moves until you say `y`.
- Nothing is ever deleted or overwritten.
- The last move can be undone.
- No dependencies: a single Python file (3.9+).

## Install

With Homebrew:

```bash
brew install eenesyilmz/tidyup/tidyup
```

With pipx:

```bash
pipx install git+https://github.com/eenesyilmz/tidyup.git
```

Or from a clone: `pipx install .`

## Use

```bash
tidyup ~/Downloads
```

This opens a menu (arrow keys, Enter, `q`): move now, automatic sorting, undo,
your own rules, duplicates, managed folders and language
(English, Türkçe, Deutsch, Français, Español).

| Command | What it does |
| --- | --- |
| `tidyup <folder> --move` | Move once, after asking |
| `tidyup <folder> --back` | Undo the last move and stop automatic sorting |
| `tidyup <folder> --stop` | Stop automatic sorting |
| `tidyup <folder> --dupes` | List identical files (deletes nothing) |
| `tidyup --list` | List automatically sorted folders |
| `tidyup --add Books .epub .mobi` | Add your own rule |
| `tidyup --remove Books` | Remove your rule |
| `tidyup --rules` | Show your rules |
| `tidyup --lang` | Change language |
| `tidyup --version` | Show the version |

If the output is not a terminal, `tidyup <folder>` only prints a preview.

## Default rules

| Folder | Files |
| --- | --- |
| Screenshots | images named like screenshots |
| Images | jpg jpeg png gif bmp tiff heic webp |
| Documents | pdf doc docx xls xlsx ppt pptx txt |
| Videos | mp4 mov mkv avi webm |
| Music | mp3 wav m4a flac aac |
| Archives | zip rar 7z tar gz |
| Installers | dmg pkg exe msi |

Your rules win over these. Hidden files, symlinks, subfolders and unknown types
stay where they are.

## Automatic sorting

Turning it on from the menu moves the listed files and then registers a
`launchd` agent, so new files are sorted even with the terminal closed. You get
a notification. When turning it on you choose when new files move: right away,
or after 1 hour, 1 day or 1 week, counted from when tidyup first sees them.
To change it, turn automatic sorting off and on again. It refuses your home folder, the disk root and git repositories.

Errors are written to `~/Library/Logs/tidyup.log`. After upgrading tidyup, turn
automatic sorting off and on again: the background agent runs a copy.

## Uninstall

Run `tidyup --list`, stop each folder with `tidyup <folder> --stop`, then
`pipx uninstall tidyup`. Settings live in `~/.tidyup`.

Homebrew users uninstall with `brew uninstall tidyup`.

## Develop

```bash
python3 -m unittest discover -s tests
```

MIT License.
