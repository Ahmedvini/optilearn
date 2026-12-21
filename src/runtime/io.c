#include <ctype.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

static _Noreturn void runtime_error(const char *message) {
  fprintf(stderr, "optilearn: %s\n", message);
  exit(EXIT_FAILURE);
}

int32_t optilearn_read_int(void) {
  int byte;
  do {
    byte = getchar();
  } while (isspace(byte));

  const int negative = byte == '-';
  if (negative || byte == '+') {
    byte = getchar();
  }
  if (byte < '0' || byte > '9') {
    runtime_error("read_int expected a signed 32-bit integer");
  }
  const uint32_t limit = (uint32_t)INT32_MAX + (uint32_t)negative;
  uint32_t magnitude = 0;
  do {
    const uint32_t digit = (uint32_t)(byte - '0');
    if (magnitude > (limit - digit) / 10) {
      runtime_error("read_int input is out of range");
    }
    magnitude = magnitude * 10 + digit;
    byte = getchar();
  } while (byte >= '0' && byte <= '9');

  if ((byte == EOF && ferror(stdin)) || (byte != EOF && !isspace(byte))) {
    runtime_error("read_int expected a signed 32-bit integer");
  }
  if (negative && magnitude == (uint32_t)INT32_MAX + 1) {
    return INT32_MIN;
  }
  return negative ? -(int32_t)magnitude : (int32_t)magnitude;
}

int32_t optilearn_print_int(int32_t value) {
  if (printf("%" PRId32 "\n", value) < 0 || fflush(stdout) == EOF) {
    runtime_error("print_int could not write stdout");
  }
  return value;
}

int32_t optilearn_print_char(int32_t value) {
  if (value < 0 || value > 127) {
    runtime_error("print_char expected an ASCII code from 0 through 127");
  }
  if (putchar((unsigned char)value) == EOF || fflush(stdout) == EOF) {
    runtime_error("print_char could not write stdout");
  }
  return value;
}
