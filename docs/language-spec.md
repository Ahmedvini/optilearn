# OptiLang v1

An OptiLang source file contains one or more integer function definitions. It
must define `int main()`. Functions may call definitions anywhere in the file,
including themselves. Duplicate definitions, prototypes and overloads are
outside the language.

Source is ASCII. Identifiers match `[A-Za-z_][A-Za-z0-9_]*`. Integer literals
contain decimal digits. Keywords are `int`, `if`, `else`, `while`, `for`,
`break`, `continue` and `return`. Spaces, tabs, other ASCII whitespace, `//` line comments and
non-nested `/* */` comments are ignored. Invalid bytes and unterminated comments
produce diagnostics. Locations count bytes, with each LF starting a new line.

```text
program      = function+ ;
function     = "int" identifier "(" [parameters] ")" block ;
parameters   = "int" identifier { "," "int" identifier } ;
block        = "{" { statement } "}" ;
statement    = block | declaration ";" | assignment ";" | call ";" | if | while | for
             | "break" ";" | "continue" ";" | return ;
declaration  = "int" identifier ( "=" expression | "[" integer "]" ) ;
assignment   = lvalue "=" expression ;
lvalue       = identifier [ "[" expression "]" ] ;
if           = "if" "(" expression ")" statement [ "else" statement ] ;
while        = "while" "(" expression ")" statement ;
for          = "for" "(" [declaration | assignment] ";" [expression]
               ";" [assignment] ")" statement ;
return       = "return" expression ";" ;
expression   = equality ;
equality     = ordering { ("==" | "!=") ordering } ;
ordering     = addition { ("<" | "<=" | ">" | ">=") addition } ;
addition     = product { ("+" | "-") product } ;
product      = unary { ("*" | "/" | "%") unary } ;
unary        = ("+" | "-") unary | primary ;
primary      = integer | lvalue | call | "(" expression ")" ;
call         = identifier "(" [expression { "," expression }] ")" ;
```

Binary operators associate left. Prefix operators associate right. An `else`
binds to the nearest unmatched `if`. Arguments and operands evaluate from left
to right. Assignment is a statement.

All values are signed 32-bit integers. Comparisons evaluate to 0 or 1 and
conditions test for nonzero. Addition, subtraction, multiplication and unary
negation wrap modulo 2^32. Division truncates toward zero and remainder follows
the dividend's sign. A zero divisor or the pair -2147483648 and -1 is an error
for both division and remainder. The compiler rejects constant invalid
operations and emits a runtime trap for dynamic invalid operations. Literal
magnitudes above 2147483647 are rejected except 2147483648 when directly negated
(grouping parentheses are transparent).

A block introduces a lexical scope. Each unbraced branch or loop body also
introduces its own scope. Function parameters share the outermost body scope.
Inner scopes may shadow variables. A declaration's initializer resolves names
before the new binding becomes visible. Duplicate declarations and missing
names or wrong argument counts are diagnosed. Variables and functions use
separate name spaces. All paths must return a value. A loop is conservatively
treated as potentially executing zero times.

A `for` initializer runs once. An omitted test is true. The increment runs
after each completed iteration, including a `continue`. An initializer
declaration is visible in the test, increment and body. Its scope ends with
the loop. `break` exits the innermost loop. `continue` jumps to the increment
of a `for` loop or to the test of a `while` loop. Either statement outside a
loop is an error.

Local arrays have a fixed length given by a decimal integer literal between 1
and 2147483647. They use stack storage and start with all elements set to zero
each time the declaration executes. Array elements are signed integers with
indices from zero through length minus one. An array name requires an index.
Assignment evaluates and checks the index before evaluating the value to store.
The compiler diagnoses constant out-of-bounds indices and emits a runtime trap
for dynamic out-of-bounds indices.

The built-in `read_int()` consumes a whitespace-delimited signed decimal
integer from stdin. It supports a leading plus or minus and exits with an error
for missing, malformed or out-of-range input. `print_int(value)` writes the
integer followed by a newline to stdout and returns the value. `print_char(value)`
writes one ASCII character (code 0 through 127) without a newline and returns
the value; out-of-range values are runtime errors. Calls may appear as statements.
A function defined in the source takes precedence over a
built-in with the same name. The driver links the I/O runtime when emitting an
executable that uses any I/O built-in. To link emitted IR directly with
`clang-18`, add the installed `liboptilearn-runtime.a` to the link command.

Globals, pointers, array parameters, floating point, strings, structs, casts,
logical operators, uninitialized scalars and external declarations are deferred.

The compiler reports errors as `file:line:column: error: message` and exits
nonzero. Executables communicate the low eight bits of the return value as a
POSIX process status. For example, the sum benchmark returns 5050 and exits with
status 186. Use `print_int` to display a full-width result.

## Check source without building

`optilearn check SOURCE` parses and analyzes a file. Use `-` as the source
to read stdin. Checks exit with status 0 for valid code, 1 for errors, and 2
for invalid command arguments.

With `--format json`, successful source reads produce an object on stdout with
`schema_version` set to 1 and a `diagnostics` array. Each entry contains a
`severity`, a `message`, and a `range` with inclusive `start` and exclusive
`end` positions. Each position has a one-based `line` and byte `column`, and a
zero-based byte `offset`. Valid input produces an empty diagnostics array.
Input and usage failures are written to stderr.
