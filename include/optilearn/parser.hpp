#pragma once

#include "optilearn/ast.hpp"

#include <string_view>

namespace optilearn {

bool parse(std::string_view source, Program &program, std::vector<Diagnostic> &diagnostics);

} // namespace optilearn
