#include "llvm/IR/Constants.h"
#include "llvm/IR/Function.h"
#include "llvm/IR/IRBuilder.h"
#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Verifier.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Support/Error.h"
#include "llvm/Support/raw_ostream.h"

#include <string>

int main() {
  for (const auto *pipeline : {"default<O1>", "default<O2>", "default<O3>"}) {
    llvm::LLVMContext context;
    llvm::Module module("api-smoke", context);
    llvm::IRBuilder<> builder(context);
    auto *type = llvm::FunctionType::get(builder.getInt32Ty(), false);
    auto *function = llvm::Function::Create(type, llvm::Function::ExternalLinkage, "main", module);
    auto *block = llvm::BasicBlock::Create(context, "entry", function);
    builder.SetInsertPoint(block);
    auto *slot = builder.CreateAlloca(builder.getInt32Ty());
    builder.CreateStore(builder.getInt32(42), slot);
    builder.CreateRet(builder.CreateLoad(builder.getInt32Ty(), slot));
    if (llvm::verifyModule(module, &llvm::errs())) {
      return 1;
    }
    llvm::LoopAnalysisManager loops;
    llvm::FunctionAnalysisManager functions;
    llvm::CGSCCAnalysisManager cgscc;
    llvm::ModuleAnalysisManager modules;
    llvm::PassBuilder passes;
    passes.registerModuleAnalyses(modules);
    passes.registerCGSCCAnalyses(cgscc);
    passes.registerFunctionAnalyses(functions);
    passes.registerLoopAnalyses(loops);
    passes.crossRegisterProxies(loops, functions, cgscc, modules);
    llvm::ModulePassManager manager;
    if (auto error = passes.parsePassPipeline(manager, pipeline)) {
      llvm::logAllUnhandledErrors(std::move(error), llvm::errs());
      return 1;
    }
    manager.run(module, modules);
    auto *ret = llvm::dyn_cast<llvm::ReturnInst>(function->back().getTerminator());
    auto *value = ret ? llvm::dyn_cast<llvm::ConstantInt>(ret->getReturnValue()) : nullptr;
    if (llvm::verifyModule(module, &llvm::errs()) || !value || value->getSExtValue() != 42 ||
        function->getInstructionCount() != 1) {
      llvm::errs() << "Pipeline did not preserve and simplify return 42: " << pipeline << '\n';
      return 1;
    }
    llvm::outs() << pipeline << ": verified return 42 and memory elimination\n";
  }
  llvm::PassBuilder passes;
  llvm::ModulePassManager manager;
  auto error = passes.parsePassPipeline(manager, "not-an-optilearn-pipeline");
  if (!error) {
    llvm::errs() << "Invalid pipeline was accepted\n";
    return 1;
  }
  llvm::consumeError(std::move(error));
  llvm::LLVMContext context;
  llvm::Module invalid("invalid", context);
  auto *function =
      llvm::Function::Create(llvm::FunctionType::get(llvm::Type::getInt32Ty(context), false),
                             llvm::Function::ExternalLinkage, "broken", invalid);
  llvm::BasicBlock::Create(context, "unterminated", function);
  std::string diagnostics;
  llvm::raw_string_ostream output(diagnostics);
  if (!llvm::verifyModule(invalid, &output) ||
      diagnostics.find("terminator") == std::string::npos) {
    llvm::errs() << "Verifier did not diagnose missing terminator\n";
    return 1;
  }
  return 0;
}
