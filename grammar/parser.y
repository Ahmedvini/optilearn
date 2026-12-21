%skeleton "lalr1.cc"
%require "3.8"
%define api.namespace {optilearn}
%define api.parser.class {Parser}
%define api.token.constructor
%define api.value.type variant
%define api.location.type {optilearn::SourceRange}
%define parse.error detailed
%define parse.lac full
%locations
%expect 0

%code requires {
#include "optilearn/ast.hpp"

namespace optilearn { class Lexer; }
}

%parse-param { optilearn::Lexer &lexer }
%parse-param { optilearn::Program &program }
%parse-param { std::vector<optilearn::Diagnostic> &diagnostics }
%lex-param { optilearn::Lexer &lexer }

%code {
#include "optilearn/lexer.hpp"
#include "optilearn/parser.hpp"

namespace optilearn {

static Parser::symbol_type yylex(Lexer &lexer) {
  auto token = lexer.next();
  switch (token.kind) {
  case TokenKind::Invalid: throw Parser::syntax_error(token.range, token.text);
  case TokenKind::End: return Parser::make_END(token.range);
  case TokenKind::Name: return Parser::make_NAME(std::move(token.text), token.range);
  case TokenKind::Integer: return Parser::make_INTEGER(token.magnitude, token.range);
  case TokenKind::Int: return Parser::make_INT(token.range);
  case TokenKind::If: return Parser::make_IF(token.range);
  case TokenKind::Else: return Parser::make_ELSE(token.range);
  case TokenKind::While: return Parser::make_WHILE(token.range);
  case TokenKind::For: return Parser::make_FOR(token.range);
  case TokenKind::Break: return Parser::make_BREAK(token.range);
  case TokenKind::Continue: return Parser::make_CONTINUE(token.range);
  case TokenKind::Return: return Parser::make_RETURN(token.range);
  case TokenKind::LParen: return Parser::make_LPAREN(token.range);
  case TokenKind::RParen: return Parser::make_RPAREN(token.range);
  case TokenKind::LBrace: return Parser::make_LBRACE(token.range);
  case TokenKind::RBrace: return Parser::make_RBRACE(token.range);
  case TokenKind::LBracket: return Parser::make_LBRACKET(token.range);
  case TokenKind::RBracket: return Parser::make_RBRACKET(token.range);
  case TokenKind::Semicolon: return Parser::make_SEMICOLON(token.range);
  case TokenKind::Comma: return Parser::make_COMMA(token.range);
  case TokenKind::Assign: return Parser::make_ASSIGN(token.range);
  case TokenKind::Plus: return Parser::make_PLUS(token.range);
  case TokenKind::Minus: return Parser::make_MINUS(token.range);
  case TokenKind::Star: return Parser::make_STAR(token.range);
  case TokenKind::Slash: return Parser::make_SLASH(token.range);
  case TokenKind::Percent: return Parser::make_PERCENT(token.range);
  case TokenKind::Equal: return Parser::make_EQUAL(token.range);
  case TokenKind::NotEqual: return Parser::make_NOT_EQUAL(token.range);
  case TokenKind::Less: return Parser::make_LESS(token.range);
  case TokenKind::LessEqual: return Parser::make_LESS_EQUAL(token.range);
  case TokenKind::Greater: return Parser::make_GREATER(token.range);
  case TokenKind::GreaterEqual: return Parser::make_GREATER_EQUAL(token.range);
  }
  throw Parser::syntax_error(token.range, "unknown token kind");
}

} // namespace optilearn
}

%token END 0 "end of file"
%token INT "int" IF "if" ELSE "else" WHILE "while" RETURN "return"
%token FOR "for" BREAK "break" CONTINUE "continue"
%token <std::string> NAME "identifier"
%token <std::uint32_t> INTEGER "integer"
%token LPAREN "(" RPAREN ")" LBRACE "{" RBRACE "}" SEMICOLON ";" COMMA "," ASSIGN "="
%token LBRACKET "[" RBRACKET "]"
%token PLUS "+" MINUS "-" STAR "*" SLASH "/" PERCENT "%"
%token EQUAL "==" NOT_EQUAL "!=" LESS "<" LESS_EQUAL "<=" GREATER ">" GREATER_EQUAL ">="

/* Give 'else' higher precedence than an if without an else. */
%precedence IF_WITHOUT_ELSE
%precedence ELSE

%type <optilearn::Program> functions
%type <optilearn::Function> function
%type <std::vector<optilearn::Binding>> parameters parameter_list
%type <std::vector<optilearn::StmtPtr>> statements
%type <optilearn::StmtPtr> block statement declaration assignment for_init for_step
%type <optilearn::ExprPtr> expr equality ordering addition product unary primary lvalue call for_test
%type <std::vector<optilearn::ExprPtr>> arguments argument_list

%%
input: functions END { program = std::move($1); };

functions:
  function { $$.push_back(std::move($1)); }
| functions function { $$ = std::move($1); $$.push_back(std::move($2)); }
;

function:
  INT NAME LPAREN parameters RPAREN block {
    $$ = Function{{@2, std::move($2)}, std::move($4), std::move($6)};
  }
;

parameters: %empty {} | parameter_list { $$ = std::move($1); };
parameter_list:
  INT NAME { $$.push_back(Binding{@2, std::move($2)}); }
| parameter_list COMMA INT NAME {
    $$ = std::move($1); $$.push_back(Binding{@4, std::move($4)});
  }
;

block: LBRACE statements RBRACE { $$ = optilearn::statement(@$, Block{std::move($2)}); };
statements:
  %empty {}
| statements statement { $$ = std::move($1); $$.push_back(std::move($2)); }
;

statement:
  block { $$ = std::move($1); }
| declaration SEMICOLON { $$ = std::move($1); $$->range = @$; }
| assignment SEMICOLON { $$ = std::move($1); $$->range = @$; }
| call SEMICOLON { $$ = optilearn::statement(@$, CallStatement{std::move($1)}); }
| IF LPAREN expr RPAREN statement %prec IF_WITHOUT_ELSE {
    $$ = optilearn::statement(@$, If{std::move($3), std::move($5), nullptr});
  }
| IF LPAREN expr RPAREN statement ELSE statement {
    $$ = optilearn::statement(@$, If{std::move($3), std::move($5), std::move($7)});
  }
| WHILE LPAREN expr RPAREN statement {
    $$ = optilearn::statement(@$, While{std::move($3), std::move($5)});
  }
| FOR LPAREN for_init SEMICOLON for_test SEMICOLON for_step RPAREN statement {
    $$ = optilearn::statement(@$, For{std::move($3), std::move($5), std::move($7), std::move($9)});
  }
| BREAK SEMICOLON { $$ = optilearn::statement(@$, Break{}); }
| CONTINUE SEMICOLON { $$ = optilearn::statement(@$, Continue{}); }
| RETURN expr SEMICOLON { $$ = optilearn::statement(@$, Return{std::move($2)}); }
;

declaration:
  INT NAME ASSIGN expr {
    $$ = optilearn::statement(@$, Declaration{{@2, std::move($2)}, std::move($4)});
  }
| INT NAME LBRACKET INTEGER RBRACKET {
    $$ = optilearn::statement(@$, Declaration{{@2, std::move($2), $4}, nullptr});
  }
;
assignment: lvalue ASSIGN expr {
  $$ = optilearn::statement(@$, Assignment{std::move($1), std::move($3)});
};
for_init: %empty {} | declaration { $$ = std::move($1); } | assignment { $$ = std::move($1); };
for_test: %empty {} | expr { $$ = std::move($1); };
for_step: %empty {} | assignment { $$ = std::move($1); };

expr: equality { $$ = std::move($1); };
equality:
  ordering { $$ = std::move($1); }
| equality EQUAL ordering { $$ = expression(@$, Binary{Operator::Equal, std::move($1), std::move($3)}); }
| equality NOT_EQUAL ordering { $$ = expression(@$, Binary{Operator::NotEqual, std::move($1), std::move($3)}); }
;
ordering:
  addition { $$ = std::move($1); }
| ordering LESS addition { $$ = expression(@$, Binary{Operator::Less, std::move($1), std::move($3)}); }
| ordering LESS_EQUAL addition { $$ = expression(@$, Binary{Operator::LessEqual, std::move($1), std::move($3)}); }
| ordering GREATER addition { $$ = expression(@$, Binary{Operator::Greater, std::move($1), std::move($3)}); }
| ordering GREATER_EQUAL addition { $$ = expression(@$, Binary{Operator::GreaterEqual, std::move($1), std::move($3)}); }
;
addition:
  product { $$ = std::move($1); }
| addition PLUS product { $$ = expression(@$, Binary{Operator::Add, std::move($1), std::move($3)}); }
| addition MINUS product { $$ = expression(@$, Binary{Operator::Subtract, std::move($1), std::move($3)}); }
;
product:
  unary { $$ = std::move($1); }
| product STAR unary { $$ = expression(@$, Binary{Operator::Multiply, std::move($1), std::move($3)}); }
| product SLASH unary { $$ = expression(@$, Binary{Operator::Divide, std::move($1), std::move($3)}); }
| product PERCENT unary { $$ = expression(@$, Binary{Operator::Remainder, std::move($1), std::move($3)}); }
;
unary:
  primary { $$ = std::move($1); }
| PLUS unary { $$ = expression(@$, Unary{Operator::Add, std::move($2)}); }
| MINUS unary { $$ = expression(@$, Unary{Operator::Subtract, std::move($2)}); }
;
primary:
  INTEGER { $$ = expression(@$, Literal{$1}); }
| lvalue { $$ = std::move($1); }
| call { $$ = std::move($1); }
| LPAREN expr RPAREN { $$ = std::move($2); $$->range = @$; }
;
lvalue:
  NAME { $$ = expression(@$, Name{std::move($1)}); }
| NAME LBRACKET expr RBRACKET {
    $$ = expression(@$, Index{{std::move($1)}, std::move($3)});
  }
;
call: NAME LPAREN arguments RPAREN { $$ = expression(@$, Call{std::move($1), std::move($3)}); };

arguments: %empty {} | argument_list { $$ = std::move($1); };
argument_list:
  expr { $$.push_back(std::move($1)); }
| argument_list COMMA expr { $$ = std::move($1); $$.push_back(std::move($3)); }
;
%%

void optilearn::Parser::error(const location_type &range, const std::string &message) {
  diagnostics.push_back({range, message});
}

bool optilearn::parse(std::string_view source, Program &program,
                     std::vector<Diagnostic> &diagnostics) {
  Lexer lexer(source);
  Program parsed;
  Parser parser(lexer, parsed, diagnostics);
  if (parser.parse() != 0) {
    return false;
  }
  program = std::move(parsed);
  return true;
}
