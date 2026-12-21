# OptiLearn for VS Code

Edit OptiLang `.opt` files with syntax highlighting, bracket matching, comment
commands, and snippets for `main`, loops, arrays, and integer I/O.

## Install and configure

From the Extensions menu, choose **Install from VSIX…** and select
`optilearn-0.1.0.vsix`. Install the OptiLearn compiler on Linux and put
`optilearn` on PATH, or set `optilearn.compilerPath` to the binary. For example,
when opening the OptiLearn source repo after a development build, use
`build/dev/optilearn` as the workspace setting.

Live diagnostics use the compiler's `check` command. Build the compiler
from the same source revision as the extension to enable this feature.
Building native executables also requires `clang-18` on PATH.

## Commands and settings

Open a saved `.opt` file to run commands from the Command Palette. Build
commands save edits and place executables in a `.optilearn` directory beside
the source.

| Command | Result |
|---|---|
| OptiLearn: Build | Compile the file to a native executable. |
| OptiLearn: Build and Run | Start the executable in an integrated terminal that accepts `read_int()` input. |
| OptiLearn: Show LLVM IR | Preview optimized IR in the OptiLearn LLVM IR output channel. |
| OptiLearn: Explain Pipeline Choice | Show the fixed pipeline or the model's predictions and decision. |

Live checking reads editor buffers, including unsaved changes, and reports errors
in the Problems panel. Use `optilearn.liveDiagnostics` to toggle it. Set
`optilearn.pipeline` to `O1`, `O2`, `O3`, or `ML`. The default is `O2`.
When using ML, set `optilearn.modelPath` to the Ridge model you want to use.
Editing features work in Restricted Mode. Compiler commands and live checking
require a trusted workspace.

## Package from source

Use Node.js 22 or newer. Run the command below from `editors/vscode`.

```bash
npm run package
```
