#include "optilearn/lexer.hpp"

#include <iostream>

using optilearn::Lexer;
using optilearn::TokenKind;

int main() {
  Lexer lexer("// comment\r\nint /* block\n */ name <= 0002147483648;");
  const auto keyword = lexer.next();
  const auto name = lexer.next();
  const auto comparison = lexer.next();
  const auto integer = lexer.next();
  if (keyword.kind != TokenKind::Int || keyword.range.begin.line != 2 ||
      keyword.range.begin.column != 1 || keyword.range.begin.offset != 12 ||
      name.kind != TokenKind::Name || name.text != "name" || name.range.begin.line != 3 ||
      name.range.begin.column != 5 || comparison.kind != TokenKind::LessEqual ||
      integer.kind != TokenKind::Integer || integer.magnitude != 2147483648u ||
      lexer.next().kind != TokenKind::Semicolon || lexer.next().kind != TokenKind::End) {
    std::cerr << "unexpected token or source location\n";
    return 1;
  }

  Lexer invalid("@ 2147483649\n/*");
  if (invalid.next().text != "invalid source byte" ||
      invalid.next().text != "integer literal is out of range") {
    std::cerr << "expected invalid byte and overflow diagnostics\n";
    return 1;
  }
  const auto comment = invalid.next();
  if (comment.kind != TokenKind::Invalid || comment.text != "unterminated block comment" ||
      comment.range.begin.line != 2 || comment.range.end.offset != 15) {
    std::cerr << "expected unterminated comment with range\n";
    return 1;
  }
}
