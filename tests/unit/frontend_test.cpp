#include "optilearn/parser.hpp"
#include "optilearn/sema.hpp"

#include <iostream>
#include <utility>

using namespace optilearn;

int main() {
  Program program;
  std::vector<Diagnostic> diagnostics;
  const auto *source = "int main() { int x = 9; if (1) if (0) x = 2; else x = 3; "
                       "{ int x = x + 1; x = x + 1; } return x - 1 - 2 * 3; }";
  if (!parse(source, program, diagnostics) || !analyze(program, diagnostics)) {
    std::cerr << "valid program failed\n";
    return 1;
  }
  const auto &body = std::get<Block>(program.front().body->node).statements;
  const auto &outer = std::get<If>(body[1]->node);
  const auto &result = std::get<Return>(body.back()->node);
  const auto &subtract = std::get<Binary>(result.value->node);
  if (outer.elseBranch || !std::get<If>(outer.thenBranch->node).elseBranch ||
      subtract.op != Operator::Subtract ||
      std::get<Binary>(subtract.left->node).op != Operator::Subtract ||
      std::get<Binary>(subtract.right->node).op != Operator::Multiply) {
    std::cerr << "unexpected parse tree\n";
    return 1;
  }
  const auto &inner = std::get<Block>(body[2]->node).statements;
  const auto &shadow = std::get<Declaration>(inner[0]->node);
  const auto &initializer = std::get<Binary>(shadow.initializer->node);
  const auto &assignment = std::get<Assignment>(inner[1]->node);
  if (std::get<Name>(initializer.left->node).binding !=
          &std::get<Declaration>(body[0]->node).binding ||
      std::get<Name>(assignment.target->node).binding != &shadow.binding) {
    std::cerr << "unexpected binding for a shadowed name\n";
    return 1;
  }

  for (const auto &[invalid, expected] : {
           std::pair{"int main() {\nreturn 1 }", "syntax error"},
           {"int main() {\nreturn @; }", "invalid source byte"},
           {"int main() {\nint x = x; return x; }", "undeclared variable"},
           {"int f(int x) {\nint x = 0; return x; } int main(){return f(0);}",
            "duplicate declaration"},
           {"int main() {\nif (1) int x = 2; return x; }", "undeclared variable"},
           {"int main() {\nreturn main(1); }", "wrong argument count"},
           {"int main() {\nreturn (-2147483648) / -1; }", "overflows"},
       }) {
    Program rejected;
    diagnostics.clear();
    const bool parsed = parse(invalid, rejected, diagnostics);
    if ((parsed && analyze(rejected, diagnostics)) || diagnostics.empty() ||
        diagnostics.front().range.begin.line != 2 ||
        diagnostics.front().message.find(expected) == std::string::npos) {
      std::cerr << "expected " << expected << " for " << invalid << '\n';
      return 1;
    }
  }
}
