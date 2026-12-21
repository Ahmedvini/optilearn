%option reentrant noyywrap nounput noinput nodefault never-interactive
%x COMMENT

%{
#include "optilearn/lexer.hpp"

#include <charconv>
#include <climits>
#include <stdexcept>
#include <utility>

using optilearn::Lexer;
using optilearn::Token;
using optilearn::TokenKind;

#define YY_DECL static Token readToken(yyscan_t yyscanner, Lexer &lexer)
#define YY_USER_ACTION lexer.consume(std::string_view(yytext, static_cast<std::size_t>(yyleng)));
%}

%%
[ \t\r\n\f\v]+       {}
"//"[^\n]*           {}
"/*"                 { lexer.beginComment(); BEGIN(COMMENT); }
<COMMENT>"*/"        { BEGIN(INITIAL); }
<COMMENT>[^*\n]+     {}
<COMMENT>[*\n]       {}
<COMMENT><<EOF>>     { BEGIN(INITIAL); return lexer.unterminatedComment(); }

"int"                { return lexer.token(TokenKind::Int); }
"if"                 { return lexer.token(TokenKind::If); }
"else"               { return lexer.token(TokenKind::Else); }
"while"              { return lexer.token(TokenKind::While); }
"for"                { return lexer.token(TokenKind::For); }
"break"              { return lexer.token(TokenKind::Break); }
"continue"           { return lexer.token(TokenKind::Continue); }
"return"             { return lexer.token(TokenKind::Return); }
[A-Za-z_][A-Za-z_0-9]* { return lexer.token(TokenKind::Name, yytext); }
[0-9]+               { return lexer.integer(yytext); }

"("                  { return lexer.token(TokenKind::LParen); }
")"                  { return lexer.token(TokenKind::RParen); }
"{"                  { return lexer.token(TokenKind::LBrace); }
"}"                  { return lexer.token(TokenKind::RBrace); }
"["                  { return lexer.token(TokenKind::LBracket); }
"]"                  { return lexer.token(TokenKind::RBracket); }
";"                  { return lexer.token(TokenKind::Semicolon); }
","                  { return lexer.token(TokenKind::Comma); }
"="                  { return lexer.token(TokenKind::Assign); }
"+"                  { return lexer.token(TokenKind::Plus); }
"-"                  { return lexer.token(TokenKind::Minus); }
"*"                  { return lexer.token(TokenKind::Star); }
"/"                  { return lexer.token(TokenKind::Slash); }
"%"                  { return lexer.token(TokenKind::Percent); }
"=="                 { return lexer.token(TokenKind::Equal); }
"!="                 { return lexer.token(TokenKind::NotEqual); }
"<"                  { return lexer.token(TokenKind::Less); }
"<="                 { return lexer.token(TokenKind::LessEqual); }
">"                  { return lexer.token(TokenKind::Greater); }
">="                 { return lexer.token(TokenKind::GreaterEqual); }
.                    { return lexer.token(TokenKind::Invalid, "invalid source byte"); }
<<EOF>>              { return lexer.end(); }
%%

namespace optilearn {

Lexer::Lexer(std::string_view source) {
  if (source.size() > static_cast<std::size_t>(INT_MAX - 2)) {
    throw std::runtime_error("source exceeds Flex buffer limit");
  }
  if (yylex_init(&scanner_) != 0) {
    throw std::runtime_error("could not initialize lexer");
  }
  yy_scan_bytes(source.empty() ? "" : source.data(), static_cast<int>(source.size()), scanner_);
}

Lexer::~Lexer() { yylex_destroy(scanner_); }

Token Lexer::next() { return readToken(scanner_, *this); }

void Lexer::consume(std::string_view bytes) {
  range_.begin = range_.end;
  for (char byte : bytes) {
    ++range_.end.offset;
    if (byte == '\n') {
      ++range_.end.line;
      range_.end.column = 1;
    } else {
      ++range_.end.column;
    }
  }
}

Token Lexer::token(TokenKind kind, std::string text) const {
  return {kind, range_, std::move(text)};
}

Token Lexer::integer(std::string_view digits) const {
  // Remove leading zeros so valid magnitudes fit regardless of spelling length.
  const auto first = digits.find_first_not_of('0');
  if (first == std::string_view::npos) {
    return token(TokenKind::Integer);
  }
  digits.remove_prefix(first);
  std::uint32_t value = 0;
  const auto parsed = std::from_chars(digits.data(), digits.data() + digits.size(), value);
  if (parsed.ec != std::errc{} || value > 2147483648u) {
    return token(TokenKind::Invalid, "integer literal is out of range");
  }
  return {TokenKind::Integer, range_, {}, value};
}

Token Lexer::end() const { return {TokenKind::End, {range_.end, range_.end}, {}}; }

Token Lexer::unterminatedComment() const {
  return {TokenKind::Invalid, {commentStart_, range_.end}, "unterminated block comment"};
}

} // namespace optilearn
