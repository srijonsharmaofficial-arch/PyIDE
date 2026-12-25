> **Easiest way:** open **View > Theme > Theme editor**, click any colour box to pick a colour, and press **Save theme**.
> The rest of this guide is for people who prefer to write the theme file by hand.

# Make your own PyIDE theme

A theme is one small text file. You do not need to know how to program. Change some colours, save, and PyIDE updates **while it is running**.

## The quick way

1. Open PyIDE and choose **View > Theme > Create your own theme...**
2. Type a name. PyIDE saves a ready-made file, switches to it and opens it in a tab.
3. Change a colour, for example `"accent": "#ff7a59"`, and press **Ctrl+S**.
4. Within about a second the whole app changes. Keep editing until you like it.

Your theme now appears in **View > Theme** and in the theme picker, and PyIDE remembers it.

## Where theme files live

| System | Folder |
|---|---|
| Windows | `%APPDATA%\PyIDE\themes\` (paste that into the File Explorer address bar) |
| macOS / Linux | `~/.config/PyIDE/themes/` |

**View > Theme > Open themes folder** opens it. Every `*.json` file in the folder is a theme. To share a theme, send the file. To install one, drop it in the folder and choose **View > Theme > Reload themes**.

## The file format

```json
{
  "name": "Ocean",
  "base": "dark",
  "colors": {
    "bg": "#0b1d2a",
    "accent": "#4cc9f0"
  },
  "syntax": {
    "keyword": "#ff79c6",
    "string": "#a6e3a1"
  }
}
```

- `name` is what the menu shows. If you leave it out, the file name is used.
- `base` is `"dark"` or `"light"`. Anything you do not set comes from this built-in theme.
- `colors` are the app colours. `syntax` are the code colours.
- Colours are written as `#rrggbb` or the short `#rgb`, for example `#1e1e2e` or `#fa0`. Names like `red` do not work.
- You only need to list what you want to change.

### Core colours (these shape everything)

If you set only some of these, PyIDE works out the other 40-odd shades (buttons, hover colours, the current-line highlight, the error bar and so on) from them, so a few colours are enough for a good-looking theme.

| Key | What it colours |
|---|---|
| `bg` | the editor background |
| `chrome` | toolbar, tab bar, status bar, headers |
| `panel` | popups, lists, the code box in the guide |
| `line` | thin separator lines |
| `term` | the output pane background |
| `text` | normal text |
| `dim` | quiet text: hints, inactive tabs, status bar |
| `accent` | highlights, the active tab line, focus borders |
| `run` | the Run button and Fix buttons (keep it a medium green or blue, the label on it is white) |
| `err` | errors: the red dot, underline, problem bar |
| `gutter` | line numbers |
| `sel` | selected text background |
| `amber` | step-through marker and warnings |

The starting values of the built-in Dark theme, as a file:

```json
{
  "name": "My theme",
  "base": "dark",
  "colors": {
    "bg": "#181a20",
    "chrome": "#1e2128",
    "panel": "#262a33",
    "line": "#2c313b",
    "term": "#13151a",
    "text": "#d7dce5",
    "dim": "#7f8896",
    "accent": "#6ea8ff",
    "run": "#2fa968",
    "err": "#ff6b6b",
    "gutter": "#4e5666",
    "sel": "#2f4f7f",
    "amber": "#ffd166"
  },
  "syntax": {
    "keyword": "#c678dd",
    "keyword2": "#56b6c2",
    "string": "#98c379",
    "number": "#d19a66",
    "comment": "#5c6370",
    "function": "#61afef",
    "type": "#e5c07b",
    "decorator": "#e5c07b",
    "variable": "#7fbfdc",
    "fstring": "#56b6c2"
  }
}
```

### Syntax colours

| Key | Colours |
|---|---|
| `keyword` | `if`, `for`, `return`, `import`, `try` ... |
| `keyword2` | `def`, `class`, `lambda`, `and`, `or`, `not`, `in`, `is`, `True`, `False`, `None` |
| `string` | `"text"` |
| `number` | `42`, `3.14` |
| `comment` | `# notes` |
| `function` | function names and calls |
| `type` | class names, built-in types and errors |
| `decorator` | `@something` |
| `variable` | ordinary names such as variables (also names in the step-through table) |
| `fstring` | `self` and `cls` |

### Optional fine-tuning

Any of these can also go in `"colors"` when the automatic shade is not what you want:

`run_hi`, `status`, `btn`, `btn_act`, `disabled`, `scroll`, `scroll_arrow`, `pb_bg`, `pb_title`, `pb_text`, `pb_btn`, `pb_btn_fg`, `pb_btn_act`, `cyan`, `outfg`, `o_err`, `o_caret`, `red2`, `o_meta`, `o_bad`, `o_good`, `o_link`, `step_bg`, `step_btn`, `step_btn_act`, `step_btn_fg`, `step_in`, `step_fg`, `vars_fg`, `vars_h`, `chg_bg`, `vars_dim`, `inactive_sel`, `curline`, `errline`, `stepline`, `findmatch`, `bmatch`, `errrange`, `gutter_cur`, `caret_col`, `sel_fg`

Unknown keys are ignored and reported, never fatal.

## Tips for a readable theme

- Keep **text on `bg`** strongly contrasting. A good target is a contrast ratio of 7:1 or more. Free checkers: search for "WCAG contrast checker".
- Comments can be quieter than other text, but not invisible (3:1 or more).
- `sel` should be clearly different from `bg`, and `text` must still be readable on it.
- Make `chrome` slightly different from `bg` so the toolbar and tabs stand out.
- A dark theme works best when `term` is a little darker than `bg`. A light theme works best when it is a little off-white.
- For a light theme set `"base": "light"` so unset colours start from the light theme.

## When something does not work

- **The theme does not appear.** The file must end in `.json` and be in the themes folder. Choose **Reload themes**. PyIDE lists files it could not read.
- **"Theme file problem (keeping the old look)".** The JSON has a typo. The usual causes are a missing comma between two lines, a comma after the last line in a block, or single quotes instead of double quotes. Fix it and save again; the message is the line and column of the mistake.
- **A colour has no effect.** The key may be misspelled. The status bar shows what was ignored when the theme reloads.
- **The Run button text is hard to read.** The text on it is white. Choose a darker `run` colour.
- **I want the original back.** Choose **Dark** or **Light** in the theme menu. Your files are never touched.
