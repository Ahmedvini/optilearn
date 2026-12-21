#pragma once

#include "optilearn/ast.hpp"

namespace optilearn {

bool analyze(Program &program, std::vector<Diagnostic> &diagnostics);

} // namespace optilearn
