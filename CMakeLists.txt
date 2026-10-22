cmake_minimum_required(VERSION 3.24)
project(OptiLearn VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
include(CTest)
option(OPTILEARN_REQUIRE_FRONTEND_TOOLS "Require GNU Bison 3.8+ and Flex 2.6+" OFF)

# Use the exact inspected LLVM package; changing it requires a compatibility review.
find_package(LLVM 18.1.3 EXACT REQUIRED CONFIG)
message(STATUS "OptiLearn LLVM: ${LLVM_PACKAGE_VERSION} (${LLVM_DIR})")
find_package(FLEX 2.6 QUIET)
find_package(BISON 3.8 QUIET)
if(BISON_FOUND)
  execute_process(COMMAND "${BISON_EXECUTABLE}" --version
    OUTPUT_VARIABLE BISON_ID RESULT_VARIABLE BISON_STATUS)
endif()
if(NOT FLEX_FOUND OR NOT BISON_FOUND OR NOT BISON_STATUS EQUAL 0
    OR NOT BISON_ID MATCHES "GNU Bison")
  set(FRONTEND_MESSAGE "Frontend requires Flex >=2.6 and GNU Bison >=3.8. bison++ is incompatible. See docs/development-setup.md.")
  if(OPTILEARN_REQUIRE_FRONTEND_TOOLS)
    message(FATAL_ERROR "${FRONTEND_MESSAGE}")
  endif()
  message(WARNING "${FRONTEND_MESSAGE} Building scaffold only; parser is not implemented.")
endif()

function(optilearn_warnings target)
  if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
  endif()
endfunction()

add_executable(optilearn src/driver/main.cpp)
optilearn_warnings(optilearn)

if(BUILD_TESTING)
  find_package(Python3 3.12 REQUIRED COMPONENTS Interpreter)
  add_test(NAME driver_contract COMMAND "${Python3_EXECUTABLE}"
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/test_driver.py" "$<TARGET_FILE:optilearn>")

  add_executable(llvm_smoke tests/unit/llvm_smoke.cpp)
  target_include_directories(llvm_smoke SYSTEM PRIVATE ${LLVM_INCLUDE_DIRS})
  separate_arguments(LLVM_DEFINITIONS_LIST NATIVE_COMMAND "${LLVM_DEFINITIONS}")
  target_compile_options(llvm_smoke PRIVATE ${LLVM_DEFINITIONS_LIST})
  llvm_map_components_to_libnames(LLVM_LIBS Core Passes Support)
  target_link_libraries(llvm_smoke PRIVATE ${LLVM_LIBS})
  optilearn_warnings(llvm_smoke)
  add_test(NAME llvm_api_smoke COMMAND llvm_smoke)
endif()
