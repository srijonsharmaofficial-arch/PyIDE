<p align="center"><img src="assets/banner.png" width="380" alt="PyIDE"></p>

# PyIDE

A small desktop Python IDE. It runs your code with real Python and shows the real
traceback, such as `IndentationError`, `SyntaxError` and `TypeError`, in the output
pane. Mistakes are also underlined in the editor while you type, before you run anything:

- syntax errors such as a missing colon or a missing indent
- wrong number of arguments, for example `len(isbn, length)` or a call to your own function with too few arguments
- misspelled names (`totl` instead of `total`), with a "Did you mean" hint
- simple type mistakes: `"Age: " + age` when `age` is a number, `input()` compared with a number,
  `for i in len(x)`, `range(len(x) / 2)`, `math.sqroot(4)`

## What is new in 1.6.4, 1.6.3, 1.6.2, 1.6.1, 1.6.0, 1.5.6, 1.5.5, 1.5.4, 1.5.3, 1.5.2, 1.5.1 and 1.5.0

- **1.6.4:** debugger upgrade: conditional breakpoints, logpoints, stop on errors (unhandled or every one), variable history, expandable variable inspector, run to cursor, breakpoint list.
- **1.6.3:** multi-cursor editing, code folding, breadcrumbs, smarter autocomplete with automatic imports, Markdown preview, file encoding selector, block navigation.
- **1.6.2:** Code Quality Center (score, bugs, unused code, complexity, docs, style, duplicates, optional Ruff and Pylint), focus and zen mode, save output.
- **1.6.1:** Learn Python: practice exercises with tests, predict-the-output, error lessons, variable visualizer, beginner examples.
- **1.6.0:** PyPretty formatter (Prettier-style) with format on save, a VS Code-style file panel with Open Folder, command palette at the top, themed title bar.
- **1.5.6:** Go to matching bracket (Ctrl+Shift+M), Save all, Close all tabs.
- **1.5.5:** Lines tools: sort, remove duplicates, join, trim trailing spaces.
- **1.5.4:** Reopen closed tab (Ctrl+Shift+T), Close other tabs, Copy file path.
- **1.5.3:** 9 new themes (17 in all) and a **theme editor with colour pickers**: View > Theme > Theme editor. No code needed.
- **1.5.2:** automatic update checks while PyIDE is open, quiet updates on Windows, and one-click updates on macOS and Linux.
- **Projects.** Open a folder (Ctrl+Shift+O) and browse it in a sidebar (Ctrl+B). Ctrl+P opens any file by typing part of its name. Right-click the sidebar to create, rename or delete files. One file can be the project's main file (Project menu).
- **Search and rename.** Ctrl+Shift+F searches every file in the project (plain text, whole word or regular expression). F2 renames a variable, function or class everywhere it is used.
- **A real debugger.** Click beside a line number or press F9 for a breakpoint, then F6. Step over (F10), into (F11) and out (Shift+F11); see local and global variables, the call stack, and add Watch expressions.
- **Console.** Ctrl+` opens an interactive Python console next to the output. "Load this file" brings your code into it.
- **Environments and packages.** Create a virtual environment for the project and manage its packages (install, uninstall) from the Project menu.
- **Smarter code help.** Unused imports and variables are dimmed (click the count in the status bar), one click removes unused imports, Alt+Shift+F tidies spacing safely, and F1 explains selected code in plain words.
- **Snippets.** Type `forr`, `deff`, `tryex`, `ifmain`... and press Tab. Add your own in `snippets.json` (Settings > Your snippets file).
- **Outline and TODO list** (Ctrl+Shift+L). Every class and function in the file, or every TODO/FIXME comment in the project. Click one to jump to it.
- **Tests** (F7). Runs unittest (or pytest, if your project uses it) and lists passed and failed tests. Click an error line to open the file.
- **Git panel** (Ctrl+Shift+G). See changed files, stage, view the diff, commit, pull and push. Green and orange bars in the gutter show lines changed since the last commit.
- **Split view** (Ctrl+\\) shows a second file beside the one you edit (read only). A **minimap** shows the whole file at a glance; click it to jump.
- **Run history** in the Run menu lists recent runs with their time; pick one to run it again.
- **Linux installers and a Mac script.** A `.deb` and a tarball for Linux, and an `install.sh` that works on any Mac or Linux computer. (A Mac disk image was built for a while, then dropped. See below.)
- **Settings window** (Ctrl+,): font, font size, word wrap, auto-closing brackets, autosave of project files.

## What was new in 1.4.0

- **Support button.** Report a problem or suggest a feature: your browser opens a GitHub issue with PyIDE's version, Python and system details already filled in. Also copies system info and shows the error log.
- **Crash recovery.** Unsaved work is saved in the background every 20 seconds. If PyIDE or the computer stops unexpectedly, PyIDE offers to restore it.
- **Line editing.** Move lines (Alt+Up/Down), duplicate (Ctrl+Shift+D), delete (Ctrl+Shift+K), go to line (Ctrl+G).
- **Word wrap** (View menu), a **Copy** button for the output, and your zoom level is remembered.
- **Unexpected errors** are written to a log and can be reported in one click.

## What was new in 1.3.0

- **Themes.** Eight built-in themes (Dark, Light, Midnight, Dracula, Nord, Monokai, Solarized Light, High Contrast). Choose one in View > Theme or click the theme name in the status bar. It changes at once, no restart, and a preview shows as you move through the list.
- **Make your own theme.** View > Theme > Create your own theme saves a ready-made file and opens it. Edit and save, and the app updates live. See [THEMES.md](THEMES.md).
- **A cleaner look.** Thin separators, an accent stripe on the problem bar, a gutter divider and roomier editor lines.

## What was new in 1.2.0

- **Install missing packages in one click.** A `ModuleNotFoundError` shows an install button (asks first, then runs pip and re-runs your program).
- **Your session comes back.** Open files and cursor positions are restored. File > Open Recent lists your last files.
- **Parameter hints** while you type a function call, for built-ins, standard modules and your own functions.
- **Light and dark themes** (View menu).
- **Go to symbol** (Ctrl+R) and **go to definition** (F12 or Ctrl+click), across all open files.
- **Fix all** repairs every fixable problem in one click.
- **Command-line arguments** for your program (Run menu).

## First launch and updates

- The first time PyIDE starts after installing, a short welcome guide opens (Help > Welcome guide shows it again).
- PyIDE checks this repository's latest GitHub Release when it starts. When a newer version exists, an
  amber **Update** button appears in the toolbar. One click downloads the new installer, closes PyIDE and
  opens the installer, which upgrades the app in place. Settings and files are kept.
- To publish an update: `git tag v1.6.4 && git push origin v1.6.4`. GitHub builds the installer and attaches it.

## Editor

- Several files open at once in tabs (Ctrl+O can pick more than one file, Ctrl+W closes a tab, Ctrl+Tab switches).
- Eight themes plus your own ([THEMES.md](THEMES.md)), with Python syntax colours, line numbers and bracket matching.
- Autocomplete for Python keywords, built-ins, names in your file and `math.`-style module functions (Up/Down, Enter or Tab).
- Find and replace (Ctrl+F, Ctrl+H) and a command palette (Ctrl+Shift+P).
- Small and fast: one file, only Python's standard library, no plugins.

## What makes PyIDE different

- **Errors explained simply.** Every problem shows a plain-language "Why" and "How to fix" under the editor.
- **One-click Fix.** For common mistakes (missing `:`, wrong indent, missing bracket or quote, `print x`,
  `=` instead of `==`, misspelled names, a missing `import`, extra arguments such as `len(a, b)`,
  `"Age: " + age`, `for i in n`) a green **Fix** button repairs the code. One Ctrl+Z undoes it.
- **Step-by-step run (F8).** Watch the program run one line at a time. A table shows every variable
  (changed values are highlighted), the call stack and the output so far. Use Back, Next, Play or the slider.
  Esc or editing the code leaves step mode. Recording stops after 3000 steps, so endless loops are safe.

Hover is not needed: click the red bar under the editor to jump to the problem, and click again for the next one.
The checks are cautious. They only judge names that are assigned once in the file, so correct code is not flagged,
but they cannot find every type error. Python still reports the rest when you run the code.

```
Traceback (most recent call last):
  File "main.py", line 26
    validate_isbn(isbn, length)
    ^^^^^^^^^^^^^
IndentationError: expected an indented block after 'if' statement on line 25
```

## Install (Windows)

1. Open the **[Releases](../../releases/latest)** page.
2. Download `PyIDE-Setup-<version>.exe` and run it.
3. Start **PyIDE** from the Start menu.

No administrator password is needed. The installer checks whether Python is installed. If it is not,
it offers (ticked by default) to download and install Python for you, so `pip` packages and `tkinter`
work. If you decline, or the download fails, PyIDE still runs your code with a small Python that is
bundled in the installer. If Python is already installed, PyIDE uses that one.

> Windows may show a blue "Windows protected your PC" (SmartScreen) screen because
> the installer is not code-signed. Click **More info**, then **Run anyway**.
> Each release also has a `.sha256` file if you want to check the download.

## Install (macOS)

There is no macOS disk image any more (see [Why there is no macOS installer](#why-there-is-no-macos-installer)).
On a Mac, PyIDE runs from the source package. It needs Python 3 with tkinter: install Python from
[python.org](https://www.python.org/downloads/) (it includes tkinter), or run `brew install python-tk`.

**Source installer.** Download `PyIDE-<version>-source.tar.gz`, then in Terminal:

```
tar xzf PyIDE-*-source.tar.gz && cd PyIDE-*/ && ./install.sh
```

It creates `~/Applications/PyIDE.app` and a `pyide` command. `./uninstall.sh` removes it again.

## Install (Linux)

**Debian, Ubuntu, Mint:** download `PyIDE-<version>-linux-amd64.deb` from the Releases page and install it:

```
sudo apt install ./PyIDE-*-linux-amd64.deb
```

**Any other distribution:** download `PyIDE-<version>-source.tar.gz` and run the installer. It needs Python 3.8 or newer with
tkinter, and offers to install tkinter for you (apt, dnf, pacman or zypper):

```
tar xzf PyIDE-*-source.tar.gz && cd PyIDE-*/ && ./install.sh
```

PyIDE then appears in your applications menu, and the `pyide` command starts it. `./uninstall.sh` removes it
(`--purge` also deletes your settings). A ready-to-run `PyIDE-<version>-linux-x86_64.tar.gz` is available too:
unpack it and start the `PyIDE` file.

On Debian and Ubuntu the system Python is "externally managed", so `pip` refuses to install into it. In PyIDE use
**Project > Create virtual environment** and install packages there.

Settings are kept in `~/.config/PyIDE` (Linux) or `~/Library/Application Support/PyIDE` (macOS).

## Updates

PyIDE checks GitHub for a newer release when it starts. When there is one, an **Update** button appears.

| How you installed it | What the button does |
|---|---|
| Windows installer | Downloads the new installer and runs it |
| Linux `.deb` | Downloads the new `.deb` and installs it (your computer asks for your password), then restarts |
| `install.sh` (Mac or Linux) | Downloads the new `pyide.py`, keeps the old one as `pyide.py.bak`, and restarts |
| Linux `.tar.gz`, running from a git checkout | Opens the release page |

Downloads are checked against the published SHA-256 checksums.


## Run from source (Windows, macOS, Linux)

Needs Python 3.8 or newer with Tkinter (included in the python.org installers).

```
python pyide.py
python pyide.py path/to/script.py
```

## Keys

| Key | Action |
| --- | --- |
| F5 / Ctrl+Enter | Run |
| Shift+F5 | Stop |
| Ctrl+S / Ctrl+O / Ctrl+N | Save / Open / New |
| Tab / Shift+Tab | Indent / dedent |
| Ctrl+/ | Comment or uncomment lines |
| Ctrl + / Ctrl - | Zoom |
| Alt+Up / Alt+Down | Move line(s) |
| Ctrl+Shift+D / Ctrl+Shift+K | Duplicate / delete line |
| Ctrl+G | Go to line |
| F6 / F9 | Debug / toggle breakpoint |
| F10 / F11 / Shift+F11 | Step over / into / out |
| Ctrl+Shift+O / Ctrl+B / Ctrl+P | Open folder / sidebar / quick open |
| Ctrl+Shift+F | Search in files |
| F2 / F1 | Rename symbol / explain code |
| Alt+Shift+F | Format code |
| Ctrl+` | Console |
| Ctrl+, | Settings |
| F7 | Run tests |
| Ctrl+Shift+L / Ctrl+Shift+G | Outline and TODOs / Git |
| Ctrl+\\ | Split view |

Programs that call `input()` read from the **Input** box under the output. Press
Ctrl+D in that box to end the input.

## Publishing a new version (maintainers)

```
git tag v1.0.1
git push origin v1.0.1
```

The **Build installers** workflow builds Windows and Linux in parallel and attaches it to a new GitHub Release:

| Platform | Files |
|---|---|
| Windows | `PyIDE-Setup-<version>.exe` (PyInstaller, a bundled embeddable Python, Inno Setup) |
| Linux | `PyIDE-<version>-linux-amd64.deb`, `PyIDE-<version>-linux-x86_64.tar.gz` |
| Mac and Linux | `PyIDE-<version>-source.tar.gz` (runs `install.sh`) |

You can also start it by hand from the **Actions** tab; the files are then kept as build artifacts instead.
The Windows installer and the Linux builds are not code-signed.

The bundled Python is a fallback: it has no `pip` and no `tkinter`. To change its version,
edit `BUNDLED_PYTHON` in `.github/workflows/release.yml`.

## License

MIT, see [LICENSE](LICENSE).

## Releasing several versions

The `releases/` folder keeps the source of each version (`pyide-1.5.4.py`, ...). When you push a tag such as `v1.5.4`, GitHub builds that exact file, so one commit can hold many versions and you can release them one by one:

    git tag v1.5.4 && git push origin v1.5.4
    git tag v1.5.5 && git push origin v1.5.5
    git tag v1.6.4 && git push origin v1.6.4

The highest tag becomes the "Latest" release, whatever order the builds finish in. For the next version, copy `pyide.py` to `releases/pyide-X.Y.Z.py` before tagging.

## Why there is no macOS installer

From version 1.6.1 on, releases contain a Windows installer and Linux packages, but no macOS `.dmg`. This is a deliberate decision, for these reasons:

1. **It made releases fail.** The disk image had to be built on GitHub's macOS (Apple Silicon) servers. Those servers were often short of capacity, and the job failed with *"The job was not acquired by Runner of type hosted even after multiple attempts"* and *"Internal server error"*. The release step waited for all three installers, so one missing Mac build also stopped the Windows and Linux files from being published (this happened with 1.5.3).
2. **It could not be signed properly.** A Mac app that is shown to every user without a warning needs an Apple Developer ID certificate (a paid Apple membership) and notarization. The build only used an ad-hoc signature, so every first start meant right-click, Open, and macOS could say the app was "damaged" until a Terminal command was run. That is a poor first experience for the people the installer was meant to help.
3. **It only covered Apple Silicon Macs.** The disk image was built for Apple Silicon only. Intel Macs always had to use the source package anyway.

**What Mac users do instead:** download `PyIDE-<version>-source.tar.gz` from the Releases page and run `./install.sh` (see Install (macOS) above). It needs no signing, works on Intel and Apple Silicon, and updates itself from inside PyIDE.

**When it can come back:** once there is an Apple Developer ID to sign and notarize with, and the build can no longer stop the other platforms from being released. The old build steps are kept in `packaging/macos/` and in the git history.
