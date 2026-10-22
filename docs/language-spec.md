# OptiLang v1 draft (T05)

**Implemented syntax: none.** This is a proposed, deliberately limited contract
for review by both teammates and the instructor. T09–T18 implement and test it.

Files are ASCII `.opt` text. Tokens include `int`, `if`, `else`, `while`, `return`,
identifiers `[A-Za-z_][A-Za-z0-9_]*`, decimal integer literals, punctuation,
arithmetic and comparison operators. Whitespace, `//` line comments and `/* */`
non-nested comments are ignored. Unknown bytes, unterminated comments, and
out-of-range literals produce location-aware errors.

Draft grammar (EBNF; the future Bison files belong in `grammar/`):

```text
program      = function+ ;
function     = "int" identifier "(" [parameters] ")" block ;
parameters   = "int" identifier { "," "int" identifier } ;
block        = "{" { statement } "}" ;
statement    = block | declaration | assignment | if | while | return ;
declaration  = "int" identifier "=" expression ";" ;
assignment   = identifier "=" expression ";" ;
if           = "if" "(" expression ")" statement [ "else" statement ] ;
while        = "while" "(" expression ")" statement ;
return       = "return" expression ";" ;
primary      = integer | identifier | call | "(" expression ")" ;
call         = identifier "(" [expression { "," expression }] ")" ;
```

Require initialized locals initially to avoid undefined reads; uninitialized
variable declarations are deferred. Assignment is a statement, not an expression.
Operators from lowest to highest precedence: `== !=`; `< <= > >=`; `+ -`;
`* / %`; prefix unary `+ -`; primaries/calls. Binary operators associate left,
unary operators right. `else` binds to the closest unmatched `if`.

All values, parameters and returns are signed 32-bit integers; comparison results
are int 0/1 and conditions test nonzero. Proposed arithmetic: +, -, unary negation
and multiplication wrap modulo 2^32 (do not attach `nsw`); signed division truncates
toward zero, remainder follows the dividend sign. Division/remainder by zero and
INT_MIN / -1 must be diagnosed for constant cases and trap before executing the
operation for dynamic cases. T05 must approve this policy and tests before lowering;
LLVM undefined behavior must not silently define the language. Literal magnitudes
above 2147483647 are rejected except `-2147483648`, recognized with unary minus.

Function declarations are definitions; no overloads or prototypes. Resolve all
function names before bodies so forward calls work. Reject duplicates and wrong
arity. `main` has no parameters and returns int. Globals, pointers, arrays, strings,
I/O, floating point, structs, casts, for loops, break/continue, logical operators,
extern functions, and standalone expression statements are deferred. Recursion is
not in the first benchmark subset; confirm its language status before T05 closes.

Blocks introduce lexical scopes. Parameters share the outer function body scope;
inner blocks may shadow names, same-scope duplicates are errors. Use before local
declaration is an error; an initializer cannot read its own not-yet-defined local.
Require every function path to return; conservatively treat loops as possibly
executing zero times. Type, name, return, syntax and lexical errors stop compilation
with `file:line:column` diagnostics and nonzero status; never emit executable output.

`benchmarks/sources/sum.opt` has semantic return 5050, no stdout, and POSIX status
186 after executable lowering. Tests must distinguish these observations.
