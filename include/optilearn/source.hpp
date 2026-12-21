#pragma once

#include <cstddef>
#include <string>

namespace optilearn {

struct SourcePosition {
  std::size_t line = 1;
  std::size_t column = 1;
  std::size_t offset = 0;
};

struct SourceRange {
  SourcePosition begin;
  SourcePosition end;
};

struct Diagnostic {
  SourceRange range;
  std::string message;
};

} // namespace optilearn
