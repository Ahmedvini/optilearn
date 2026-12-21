#pragma once

#include "optilearn/source.hpp"

#include <cstdint>
#include <memory>
#include <optional>
#include <utility>
#include <variant>
#include <vector>

namespace optilearn {

enum class Operator {
  Add,
  Subtract,
  Multiply,
  Divide,
  Remainder,
  Equal,
  NotEqual,
  Less,
  LessEqual,
  Greater,
  GreaterEqual
};

struct Binding {
  SourceRange range;
  std::string name;
  std::optional<std::uint32_t> arraySize = std::nullopt;
};

struct Function;
struct Expr;
using ExprPtr = std::unique_ptr<Expr>;

struct Literal {
  std::uint32_t magnitude;
};
struct Name {
  std::string text;
  const Binding *binding = nullptr;
};
struct Index {
  Name array;
  ExprPtr index;
};
enum class Builtin { None, ReadInt, PrintInt, PrintChar };
struct Call {
  std::string name;
  std::vector<ExprPtr> arguments;
  const Function *target = nullptr;
  Builtin builtin = Builtin::None;
};
struct Unary {
  Operator op;
  ExprPtr operand;
};
struct Binary {
  Operator op;
  ExprPtr left;
  ExprPtr right;
};

struct Expr {
  SourceRange range;
  std::variant<Literal, Name, Index, Call, Unary, Binary> node;
  std::optional<std::uint32_t> constant;
};

struct Stmt;
using StmtPtr = std::unique_ptr<Stmt>;

struct Block {
  std::vector<StmtPtr> statements;
};
struct Declaration {
  Binding binding;
  ExprPtr initializer;
};
struct Assignment {
  ExprPtr target;
  ExprPtr value;
};
struct CallStatement {
  ExprPtr call;
};
struct If {
  ExprPtr condition;
  StmtPtr thenBranch;
  StmtPtr elseBranch;
};
struct While {
  ExprPtr condition;
  StmtPtr body;
};
struct For {
  StmtPtr initializer;
  ExprPtr condition;
  StmtPtr step;
  StmtPtr body;
};
struct Break {};
struct Continue {};
struct Return {
  ExprPtr value;
};

struct Stmt {
  SourceRange range;
  std::variant<Block, Declaration, Assignment, CallStatement, If, While, For, Break, Continue,
               Return>
      node;
};

struct Function {
  Binding binding;
  std::vector<Binding> parameters;
  StmtPtr body;
};

using Program = std::vector<Function>;

template <class Node> ExprPtr expression(SourceRange range, Node node) {
  return std::make_unique<Expr>(Expr{range, std::move(node), std::nullopt});
}

template <class Node> StmtPtr statement(SourceRange range, Node node) {
  return std::make_unique<Stmt>(Stmt{range, std::move(node)});
}

} // namespace optilearn
