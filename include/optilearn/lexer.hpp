#pragma once

#include "optilearn/source.hpp"

#include <cstdint>
#include <string_view>

namespace optilearn {

enum class TokenKind {
  End,
  Invalid,
  Int,
  If,
  Else,
  While,
  For,
  Break,
  Continue,
  Return,
  Name,
  Integer,
  LParen,
  RParen,
  LBrace,
  RBrace,
  LBracket,
  RBracket,
  Semicolon,
  Comma,
  Assign,
  Plus,
  Minus,
  Star,
  Slash,
  Percent,
  Equal,
  NotEqual,
  Less,
  LessEqual,
  Greater,
  GreaterEqual
};

struct Token {
  TokenKind kind;
  SourceRange range;
  std::string text;
  std::uint32_t magnitude = 0;
};

class Lexer {
public:
  explicit Lexer(std::string_view source);
  ~Lexer();
  Lexer(const Lexer &) = delete;
  Lexer &operator=(const Lexer &) = delete;

  Token next();

  // Called by generated scanner actions.
  void consume(std::string_view bytes);
  void beginComment() { commentStart_ = range_.begin; }
  Token token(TokenKind kind, std::string text = {}) const;
  Token integer(std::string_view digits) const;
  Token end() const;
  Token unterminatedComment() const;

private:
  void *scanner_ = nullptr;
  SourceRange range_;
  SourcePosition commentStart_;
};

} // namespace optilearn
