"use strict";

const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { readFile, writeFile } = require("node:fs/promises");
const path = require("node:path");
const vscode = require("vscode");

async function waitFor(description, condition) {
  const deadline = Date.now() + 10_000;
  while (Date.now() < deadline) {
    const value = condition();
    if (value) {
      return value;
    }
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  throw new Error("Timed out waiting for " + description);
}

async function run() {
  const workspace = process.env.OPTILEARN_TEST_WORKSPACE;
  assert.ok(workspace && process.env.OPTILEARN_TEST_COMPILER, "Use an isolated test workspace.");
  assert.equal(vscode.workspace.workspaceFolders?.[0]?.uri.fsPath, workspace);
  const settings = vscode.workspace.getConfiguration("optilearn", vscode.Uri.file(workspace));
  await settings.update("compilerPath", process.env.OPTILEARN_TEST_COMPILER, vscode.ConfigurationTarget.Workspace);

  const invalid = "int main() {\n  return /* café 🙂 */ missing;\n}\n";
  const valid = "int main() { int a[2]; a[1] = read_int(); print_int(a[1]); return a[1] != 300; }\n";
  const source = path.join(workspace, "program with spaces.opt");
  await writeFile(source, invalid);
  const document = await vscode.workspace.openTextDocument(source);
  const editor = await vscode.window.showTextDocument(document);
  assert.equal(document.languageId, "optilang");
  const compilerDiagnostics = () => vscode.languages.getDiagnostics(document.uri)
    .filter(diagnostic => diagnostic.source === "OptiLearn");
  const diagnostic = await waitFor("compiler Problems entry", () => compilerDiagnostics()[0]);
  assert.match(diagnostic.message, /undeclared variable/);
  assert.equal(document.getText(diagnostic.range), "missing");

  await editor.edit(edit => edit.replace(
    new vscode.Range(document.positionAt(0), document.positionAt(invalid.length)), valid,
  ));
  await waitFor("diagnostics to clear on an unsaved fix", () => compilerDiagnostics().length === 0);
  assert.ok(document.isDirty);
  assert.equal(await readFile(source, "utf8"), invalid);

  const executable = await vscode.commands.executeCommand("optilearn.build");
  assert.ok(executable?.endsWith("program with spaces.opt.bin"));
  assert.equal(execFileSync(executable, { input: "300\n", encoding: "utf8", timeout: 5000 }), "300\n");
  assert.equal(await readFile(source, "utf8"), valid);
  const built = await vscode.commands.executeCommand("optilearn.showIR");
  assert.match(built, /define .*@main\(/);
  const fixed = await vscode.commands.executeCommand("optilearn.explainPipeline");
  assert.equal(fixed?.pipeline, "O2");

  const oldTerminals = new Set(vscode.window.terminals);
  const results = new Map();
  const ended = vscode.tasks.onDidEndTaskProcess(event => results.set(event.execution, event.exitCode));
  try {
    const execution = await vscode.commands.executeCommand("optilearn.run");
    assert.ok(execution, "Expected an integrated-terminal task.");
    const terminal = await waitFor("a run terminal", () => vscode.window.terminals.find(t => !oldTerminals.has(t)));
    terminal.sendText("300");
    await waitFor("program exit", () => results.has(execution));
    assert.equal(results.get(execution), 0);
  } finally {
    ended.dispose();
  }

  const model = process.env.OPTILEARN_TEST_MODEL;
  if (model) {
    await settings.update("pipeline", "ML", vscode.ConfigurationTarget.Workspace);
    await settings.update("modelPath", model, vscode.ConfigurationTarget.Workspace);
    const learned = await vscode.commands.executeCommand("optilearn.explainPipeline");
    assert.equal(learned?.fallback_reason, null);
    assert.deepEqual(Object.keys(learned.predictions_ns).sort(), ["O1", "O2", "O3"]);
    assert.ok(learned.decision_reason);
  }
  console.log("OptiLearn VS Code integration smoke test passed.");
}

module.exports = { run };
