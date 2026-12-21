#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

extern int32_t workload(int32_t n) __asm__("optilearn.workload");

static uint64_t nanoseconds(struct timespec time) {
  return (uint64_t)time.tv_sec * 1000000000u + (uint64_t)time.tv_nsec;
}

int __wrap_main(int argc, char **argv) {
  if (argc != 2) {
    return 2;
  }
  char *end = NULL;
  errno = 0;
  const long input = strtol(argv[1], &end, 10);
  if (errno || end == argv[1] || *end || input < 1 || input > INT32_MAX) {
    return 2;
  }
  struct timespec start;
  struct timespec finish;
  if (clock_gettime(CLOCK_MONOTONIC, &start)) {
    return 1;
  }
  const int32_t result = workload((int32_t)input);
  if (clock_gettime(CLOCK_MONOTONIC, &finish)) {
    return 1;
  }
  printf("%" PRId32 " %" PRIu64 "\n", result, nanoseconds(finish) - nanoseconds(start));
  return 0;
}
