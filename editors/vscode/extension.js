"use strict";

const { execFile } = require("node:child_process");
const { mkdir } = require("node:fs/promises");
const path = require("node:path");
const vscode = require("vscode");

const reportPrefix = "optilearn-report ";
const supportedPipelines = ["O1", "O2", "O3", "ML"];

function compilerOptions(document) {
  const settings = vscode.workspace.getConfiguration("optilearn", document.uri);
  const folder = vscode.workspace.getWorkspaceFolder(document.uri);
  const cwd = folder?.uri.fsPath ?? (document.uri.scheme === "file" ? path.dirname(document.uri.fsPath) : undefined);
  const configured = settings.get("compilerPath").trim() || "optilearn";
  const executable = configured.includes(path.sep) ? path.resolve(cwd ?? ".", configured) : configured;
  const configuredPipeline = settings.get("pipeline");
  const pipeline = supportedPipelines.includes(configuredPipeline) ? configuredPipeline : "O2";
  const model = settings.get("modelPath");
  const flags = pipeline === "ML" ? ["--ml-guided"] : ["--pipeline", pipeline];
  if (pipeline === "ML" && model) {
    flags.push("--model", path.resolve(cwd ?? ".", model));
  }
  return { cwd, executable, flags, folder };
}

function runCompiler(options, args, { input, signal, timeout = 65_000 } = {}) {
  return new Promise((resolve, reject) => {
    const child = execFile(options.executable, args, {
      cwd: options.cwd,
      signal,
      timeout,
      maxBuffer: 8 * 1024 * 1024,
    }, (error, stdout, stderr) => {
      if (error && typeof error.code !== "number") {
        if (error.code === "ENOENT") {
          reject(new Error("OptiLearn compiler was not found. Set optilearn.compilerPath or add it to PATH."));
        } else {
          reject(error);
        }
        return;
      }
      resolve({ code: error?.code ?? 0, stdout, stderr });
    });
    child.stdin.on("error", () => {}); // The compiler may exit before it reads stdin.
    child.stdin.end(input);
  });
}

function toPosition(document, position, end) {
  if (!Number.isSafeInteger(position?.line) || position.line < 1 ||
      !Number.isSafeInteger(position.column) || position.column < 1) {
    throw new Error("The compiler returned an invalid diagnostic position.");
  }
  const line = Math.min(position.line - 1, document.lineCount - 1);
  const bytes = Buffer.from(document.lineAt(line).text);
  let column = Math.min(position.column - 1, bytes.length);
  // The lexer reports byte columns. VS Code uses UTF-16 and ranges should cover whole characters.
  while (column < bytes.length && (bytes[column] & 0xc0) === 0x80) {
    column += end ? 1 : -1;
  }
  return new vscode.Position(line, bytes.toString("utf8", 0, column).length);
}

function parseDiagnostics(result, document) {
  if (result.code !== 0 && result.code !== 1) {
    throw new Error("Live checking requires an OptiLearn compiler with the 'check' command.");
  }
  if (!result.stdout) {
    throw new Error(result.stderr.trim() || "The compiler did not return diagnostics.");
  }
  const response = JSON.parse(result.stdout);
  if (response.schema_version !== 1 || !Array.isArray(response.diagnostics)) {
    throw new Error("OptiLearn returned an unsupported diagnostic format.");
  }
  return response.diagnostics.map(({ range, message }) => {
    const start = toPosition(document, range?.start, false);
    const end = toPosition(document, range?.end, true);
    const diagnostic = new vscode.Diagnostic(new vscode.Range(start, end), message);
    diagnostic.source = "OptiLearn";
    return diagnostic;
  });
}

function isSource(document) {
  return document.languageId === "optilang" &&
    (document.uri.scheme === "file" || document.uri.scheme === "untitled");
}

function activate(context) {
  const diagnostics = vscode.languages.createDiagnosticCollection("optilang");
  const output = vscode.window.createOutputChannel("OptiLearn");
  const irOutput = vscode.window.createOutputChannel("OptiLearn LLVM IR");
  const checking = new Map();
  let lastCheckError;

  function cancelCheck(key) {
    const job = checking.get(key);
    if (job) {
      clearTimeout(job.timer);
      job.controller.abort();
      checking.delete(key);
    }
  }

  function scheduleCheck(document) {
    const key = document.uri.toString();
    cancelCheck(key);
    if (!isSource(document) || !vscode.workspace.isTrusted ||
        !vscode.workspace.getConfiguration("optilearn", document.uri).get("liveDiagnostics")) {
      diagnostics.delete(document.uri);
      return;
    }
    const controller = new AbortController();
    const job = { controller, timer: setTimeout(async () => {
      const version = document.version;
      try {
        const result = await runCompiler(compilerOptions(document), ["check", "--format", "json", "-"], {
          input: document.getText(),
          signal: controller.signal,
          timeout: 5_000,
        });
        if (!controller.signal.aborted && document.version === version) {
          diagnostics.set(document.uri, parseDiagnostics(result, document));
          lastCheckError = undefined;
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          diagnostics.delete(document.uri);
          if (error.message !== lastCheckError) {
            lastCheckError = error.message;
            output.appendLine(error.message);
          }
        }
      } finally {
        if (checking.get(key) === job) {
          checking.delete(key);
        }
      }
    }, 300) };
    checking.set(key, job);
  }

  context.subscriptions.push(diagnostics, output, irOutput, {
    dispose: () => {
      for (const key of checking.keys()) {
        cancelCheck(key);
      }
    },
  });
  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument(scheduleCheck),
    vscode.workspace.onDidChangeTextDocument(event => {
      if (event.contentChanges.length > 0) {
        scheduleCheck(event.document);
      }
    }),
    vscode.workspace.onDidCloseTextDocument(document => {
      cancelCheck(document.uri.toString());
      diagnostics.delete(document.uri);
    }),
    vscode.workspace.onDidGrantWorkspaceTrust(() => vscode.workspace.textDocuments.forEach(scheduleCheck)),
    vscode.workspace.onDidChangeConfiguration(event => {
      if (event.affectsConfiguration("optilearn")) {
        vscode.workspace.textDocuments.forEach(scheduleCheck);
      }
    }),
  );
  vscode.workspace.textDocuments.forEach(scheduleCheck);

  async function compile(document, options, flags) {
    const result = await runCompiler(options, ["compile", document.uri.fsPath, ...options.flags, ...flags]);
    if (result.code !== 0) {
      output.appendLine(result.stderr.trim() || "Compiler exited with status " + result.code);
      output.show(true);
      throw new Error("Compilation failed. See the OptiLearn output.");
    }
    return result;
  }

  function register(command, handler) {
    context.subscriptions.push(vscode.commands.registerCommand(command, async () => {
      try {
        if (!vscode.workspace.isTrusted) {
          throw new Error("Trust this workspace to use OptiLearn compiler commands.");
        }
        const document = vscode.window.activeTextEditor?.document;
        if (!document || !isSource(document) || document.isUntitled) {
          throw new Error("Open a saved .opt file to use this command.");
        }
        if (document.isDirty && !await document.save()) {
          throw new Error("Save the OptiLang file before compiling.");
        }
        return await handler(document, compilerOptions(document));
      } catch (error) {
        vscode.window.showErrorMessage(error.message);
      }
    }));
  }

  async function build(document, options) {
    const source = document.uri.fsPath;
    const directory = path.join(path.dirname(source), ".optilearn");
    const executable = path.join(directory, path.basename(source) + ".bin");
    await mkdir(directory, { recursive: true });
    const result = await compile(document, options, ["--emit-exe", executable]);
    if (result.stderr.trim()) {
      output.appendLine(result.stderr.trim());
    }
    output.appendLine("Built " + executable);
    return executable;
  }

  register("optilearn.build", async (document, options) => {
    const executable = await build(document, options);
    vscode.window.setStatusBarMessage("OptiLearn built " + path.basename(executable), 4_000);
    return executable;
  });
  register("optilearn.run", async (document, options) => {
    const executable = await build(document, options);
    const task = new vscode.Task(
      { type: "optilearn", source: document.uri.toString() },
      options.folder ?? vscode.TaskScope.Global,
      "Run " + path.basename(document.uri.fsPath),
      "OptiLearn",
      new vscode.ProcessExecution(executable, [], { cwd: path.dirname(document.uri.fsPath) }),
    );
    task.presentationOptions = { reveal: vscode.TaskRevealKind.Always, focus: true };
    return vscode.tasks.executeTask(task);
  });
  register("optilearn.showIR", async (document, options) => {
    const result = await compile(document, options, ["--emit-ir", "-"]);
    irOutput.replace(result.stdout);
    irOutput.show(true);
    return result.stdout;
  });
  register("optilearn.explainPipeline", async (document, options) => {
    const result = await compile(document, options, ["--emit-ir", "-", "--report"]);
    const report = result.stderr.split(/\r?\n/).find(line => line.startsWith(reportPrefix));
    if (!report) {
      throw new Error("The compiler did not return a pipeline report.");
    }
    const selection = JSON.parse(report.slice(reportPrefix.length));
    const reasons = {
      o2_fastest: "O2 has the lowest predicted runtime or ties for it.",
      gain_below_threshold: "The predicted improvement is below 5%.",
      gain_meets_threshold: "The predicted improvement meets the 5% threshold.",
      custom_selector: "The configured selector chose the pipeline.",
    };
    output.appendLine(path.basename(document.uri.fsPath) + " selected " + selection.pipeline);
    if (selection.fallback_reason) {
      output.appendLine("Fallback to O2 (" + selection.fallback_reason + ")");
    } else if (selection.decision_reason) {
      output.appendLine(reasons[selection.decision_reason] ?? selection.decision_reason);
    } else {
      output.appendLine("Fixed pipeline selected in OptiLearn settings.");
    }
    if (selection.predictions_ns) {
      for (const candidate of ["O1", "O2", "O3"]) {
        output.appendLine(candidate + " predicted runtime " + selection.predictions_ns[candidate].toFixed(1) + " ns");
      }
      output.appendLine("Best predicted gain over O2 " + selection.predicted_gain_pct.toFixed(2) + "%");
    }
    output.show(true);
    return selection;
  });
}

module.exports = { activate };
