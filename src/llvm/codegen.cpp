#include "optilearn/codegen.hpp"
#include "optilearn/runtime.hpp"

#include "llvm/IR/IRBuilder.h"
#include "llvm/IR/Intrinsics.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Verifier.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/TargetParser/Host.h"

#include <unordered_map>

namespace optilearn {
namespace {

class Lowering {
public:
  explicit Lowering(llvm::Module &module) : module_(module), builder_(module.getContext()) {}

  void run(const Program &program) {
    for (const auto &definition : program) {
      const auto &name = definition.binding.name;
      std::vector<llvm::Type *> types(definition.parameters.size(), builder_.getInt32Ty());
      auto *type = llvm::FunctionType::get(builder_.getInt32Ty(), types, false);
      functions_.emplace(&definition, llvm::Function::Create(
                                          type, llvm::Function::ExternalLinkage,
                                          name == "main" ? name : "optilearn." + name, module_));
    }

    for (const auto &definition : program) {
      auto *function = functions_.at(&definition);
      auto *entry = llvm::BasicBlock::Create(module_.getContext(), "entry", function);
      builder_.SetInsertPoint(entry);
      std::size_t index = 0;
      for (auto &argument : function->args()) {
        const auto &binding = definition.parameters[index++];
        argument.setName(binding.name);
        builder_.CreateStore(&argument, allocate(binding));
      }
      emit(*definition.body);
      slots_.clear();
    }
  }

private:
  llvm::AllocaInst *allocate(const Binding &binding) {
    auto &entry = builder_.GetInsertBlock()->getParent()->getEntryBlock();
    llvm::IRBuilder<> allocator(&entry, entry.begin());
    llvm::Type *type = builder_.getInt32Ty();
    if (binding.arraySize) {
      type = llvm::ArrayType::get(type, *binding.arraySize);
    }
    auto *slot = allocator.CreateAlloca(type, nullptr, binding.name + ".addr");
    slots_.emplace(&binding, slot);
    return slot;
  }

  llvm::BasicBlock *block(const llvm::Twine &name) {
    return llvm::BasicBlock::Create(module_.getContext(), name,
                                    builder_.GetInsertBlock()->getParent());
  }

  llvm::Value *value(const Expr &expression) {
    if (expression.constant) {
      return builder_.getInt32(*expression.constant);
    }
    return std::visit([&](const auto &node) { return lower(node); }, expression.node);
  }

  llvm::Value *lower(const Literal &node) { return builder_.getInt32(node.magnitude); }

  llvm::Value *lower(const Name &node) {
    return builder_.CreateLoad(builder_.getInt32Ty(), slots_.at(node.binding), node.text);
  }

  llvm::Value *address(const Index &node) {
    auto *index = value(*node.index);
    const auto &binding = *node.array.binding;
    if (!node.index->constant) {
      auto *invalid = builder_.CreateICmpUGE(index, builder_.getInt32(*binding.arraySize));
      guard(invalid, "index");
    }
    auto *slot = slots_.at(&binding);
    return builder_.CreateInBoundsGEP(slot->getAllocatedType(), slot, {builder_.getInt32(0), index},
                                      binding.name + ".element");
  }

  llvm::Value *lower(const Index &node) {
    return builder_.CreateLoad(builder_.getInt32Ty(), address(node));
  }

  llvm::Value *lower(const Call &node) {
    std::vector<llvm::Value *> arguments;
    for (const auto &argument : node.arguments) {
      arguments.push_back(value(*argument));
    }
    if (node.target) {
      return builder_.CreateCall(functions_.at(node.target), arguments, "call");
    }
    const char *symbol = node.builtin == Builtin::ReadInt     ? readIntSymbol
                         : node.builtin == Builtin::PrintChar ? printCharSymbol
                                                              : printIntSymbol;
    std::vector<llvm::Type *> types(arguments.size(), builder_.getInt32Ty());
    auto *type = llvm::FunctionType::get(builder_.getInt32Ty(), types, false);
    auto callee = module_.getOrInsertFunction(symbol, type);
    return builder_.CreateCall(callee, arguments, "call");
  }

  llvm::Value *lower(const Unary &node) {
    auto *operand = value(*node.operand);
    return node.op == Operator::Subtract ? builder_.CreateNeg(operand) : operand;
  }

  llvm::Value *lower(const Binary &node) {
    auto *left = value(*node.left);
    auto *right = value(*node.right);
    switch (node.op) {
    case Operator::Add:
      return builder_.CreateAdd(left, right);
    case Operator::Subtract:
      return builder_.CreateSub(left, right);
    case Operator::Multiply:
      return builder_.CreateMul(left, right);
    case Operator::Divide:
    case Operator::Remainder:
      guardDivision(left, right);
      return node.op == Operator::Divide ? builder_.CreateSDiv(left, right)
                                         : builder_.CreateSRem(left, right);
    case Operator::Equal:
      return integer(builder_.CreateICmpEQ(left, right));
    case Operator::NotEqual:
      return integer(builder_.CreateICmpNE(left, right));
    case Operator::Less:
      return integer(builder_.CreateICmpSLT(left, right));
    case Operator::LessEqual:
      return integer(builder_.CreateICmpSLE(left, right));
    case Operator::Greater:
      return integer(builder_.CreateICmpSGT(left, right));
    case Operator::GreaterEqual:
      return integer(builder_.CreateICmpSGE(left, right));
    }
    llvm_unreachable("unknown operator");
  }

  llvm::Value *integer(llvm::Value *condition) {
    return builder_.CreateZExt(condition, builder_.getInt32Ty());
  }

  llvm::Value *condition(const Expr &expression) {
    return builder_.CreateICmpNE(value(expression), builder_.getInt32(0));
  }

  void guardDivision(llvm::Value *left, llvm::Value *right) {
    auto *zero = builder_.CreateICmpEQ(right, builder_.getInt32(0));
    auto *min = builder_.CreateICmpEQ(left, builder_.getInt32(2147483648u));
    auto *negativeOne = builder_.CreateICmpEQ(right, builder_.getInt32(UINT32_MAX));
    guard(builder_.CreateOr(zero, builder_.CreateAnd(min, negativeOne)), "divide");
  }

  void guard(llvm::Value *invalid, llvm::StringRef operation) {
    auto *trap = block(operation + ".trap");
    auto *resume = block(operation + ".ok");
    builder_.CreateCondBr(invalid, trap, resume);
    builder_.SetInsertPoint(trap);
    builder_.CreateCall(llvm::Intrinsic::getDeclaration(&module_, llvm::Intrinsic::trap));
    builder_.CreateUnreachable();
    builder_.SetInsertPoint(resume);
  }

  void emit(const Stmt &statement) {
    std::visit([&](const auto &node) { lower(node); }, statement.node);
  }

  void lower(const Block &node) {
    for (const auto &statement : node.statements) {
      if (!builder_.GetInsertBlock()) {
        break;
      }
      emit(*statement);
    }
  }

  void lower(const Declaration &node) {
    auto *slot = allocate(node.binding);
    if (node.initializer) {
      builder_.CreateStore(value(*node.initializer), slot);
    } else {
      const auto bytes = std::uint64_t{4} * *node.binding.arraySize;
      builder_.CreateMemSet(slot, builder_.getInt8(0), bytes, llvm::MaybeAlign(4));
    }
  }

  void lower(const Assignment &node) {
    const auto *name = std::get_if<Name>(&node.target->node);
    auto *target = name ? slots_.at(name->binding) : address(std::get<Index>(node.target->node));
    builder_.CreateStore(value(*node.value), target);
  }

  void lower(const CallStatement &node) { value(*node.call); }

  void lower(const If &node) {
    auto *test = condition(*node.condition);
    auto *thenBlock = block("if.then");
    auto *merge = block("if.end");
    auto *elseBlock = node.elseBranch ? block("if.else") : merge;
    builder_.CreateCondBr(test, thenBlock, elseBlock);

    builder_.SetInsertPoint(thenBlock);
    emit(*node.thenBranch);
    const bool thenContinues = branchIfOpen(merge);
    if (node.elseBranch) {
      builder_.SetInsertPoint(elseBlock);
      emit(*node.elseBranch);
      const bool elseContinues = branchIfOpen(merge);
      if (!thenContinues && !elseContinues) {
        merge->eraseFromParent();
        return;
      }
    }
    builder_.SetInsertPoint(merge);
  }

  void lowerLoop(llvm::StringRef prefix, const Expr *test, const Stmt *step,
                 const Stmt &statement) {
    auto *check = block(prefix + ".test");
    auto *body = block(prefix + ".body");
    auto *exit = block(prefix + ".end");
    auto *next = step ? block(prefix + ".step") : check;
    builder_.CreateBr(check);
    builder_.SetInsertPoint(check);
    if (test) {
      builder_.CreateCondBr(condition(*test), body, exit);
    } else {
      builder_.CreateBr(body);
    }
    builder_.SetInsertPoint(body);
    loops_.push_back({exit, next});
    emit(statement);
    loops_.pop_back();
    branchIfOpen(next);
    if (step) {
      builder_.SetInsertPoint(next);
      emit(*step);
      builder_.CreateBr(check);
    }
    builder_.SetInsertPoint(exit);
  }

  void lower(const While &node) { lowerLoop("while", node.condition.get(), nullptr, *node.body); }

  void lower(const For &node) {
    if (node.initializer) {
      emit(*node.initializer);
    }
    lowerLoop("for", node.condition.get(), node.step.get(), *node.body);
  }

  void lower(const Break &) {
    builder_.CreateBr(loops_.back().exit);
    builder_.ClearInsertionPoint();
  }

  void lower(const Continue &) {
    builder_.CreateBr(loops_.back().next);
    builder_.ClearInsertionPoint();
  }

  void lower(const Return &node) {
    builder_.CreateRet(value(*node.value));
    builder_.ClearInsertionPoint();
  }

  bool branchIfOpen(llvm::BasicBlock *target) {
    if (!builder_.GetInsertBlock()) {
      return false;
    }
    builder_.CreateBr(target);
    return true;
  }

  struct LoopTargets {
    llvm::BasicBlock *exit;
    llvm::BasicBlock *next;
  };
  std::vector<LoopTargets> loops_;
  llvm::Module &module_;
  llvm::IRBuilder<> builder_;
  std::unordered_map<const Function *, llvm::Function *> functions_;
  std::unordered_map<const Binding *, llvm::AllocaInst *> slots_;
};

} // namespace

std::unique_ptr<llvm::Module> generateIR(const Program &program, llvm::LLVMContext &context) {
  auto module = std::make_unique<llvm::Module>("optilearn", context);
  module->setTargetTriple(llvm::sys::getDefaultTargetTriple());
  Lowering(*module).run(program);
  return module;
}

bool verifyIR(const llvm::Module &module, llvm::raw_ostream &diagnostics) {
  return !llvm::verifyModule(module, &diagnostics);
}

llvm::Error optimizeIR(llvm::Module &module, llvm::StringRef pipeline) {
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
    return error;
  }
  manager.run(module, modules);
  return llvm::Error::success();
}

} // namespace optilearn
