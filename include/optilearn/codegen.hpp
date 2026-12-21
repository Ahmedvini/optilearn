#pragma once

#include "optilearn/ast.hpp"

#include "llvm/Support/Error.h"

namespace llvm {
class LLVMContext;
class Module;
class raw_ostream;
} // namespace llvm

namespace optilearn {

std::unique_ptr<llvm::Module> generateIR(const Program &program, llvm::LLVMContext &context);
bool verifyIR(const llvm::Module &module, llvm::raw_ostream &diagnostics);
llvm::Error optimizeIR(llvm::Module &module, llvm::StringRef pipeline);

} // namespace optilearn
