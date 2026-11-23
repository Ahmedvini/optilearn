cmake_minimum_required(VERSION 3.24)
project(OptiLearn VERSION 0.2.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
include(CTest)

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
  message(FATAL_ERROR "Frontend requires Flex >=2.6 and GNU Bison >=3.8. bison++ is incompatible. See docs/development-setup.md.")
endif()

function(optilearn_warnings target)
  if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
  endif()
endfunction()

file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/generated")
flex_target(OptiLexer grammar/lexer.l "${CMAKE_CURRENT_BINARY_DIR}/generated/lexer.cpp")
bison_target(OptiParser grammar/parser.y "${CMAKE_CURRENT_BINARY_DIR}/generated/parser.cpp"
  DEFINES_FILE "${CMAKE_CURRENT_BINARY_DIR}/generated/parser.hpp"
  COMPILE_FLAGS "-Werror=conflicts-sr -Werror=conflicts-rr")
add_library(optilearn_frontend src/frontend/sema.cpp ${FLEX_OptiLexer_OUTPUTS} ${BISON_OptiParser_OUTPUTS})
target_include_directories(optilearn_frontend PUBLIC include)
optilearn_warnings(optilearn_frontend)

separate_arguments(LLVM_DEFINITIONS_LIST NATIVE_COMMAND "${LLVM_DEFINITIONS}")
llvm_map_components_to_libnames(LLVM_LIBS Core Passes Support)
add_library(optilearn_llvm src/llvm/codegen.cpp src/llvm/pipelines.cpp)
target_link_libraries(optilearn_llvm PUBLIC optilearn_frontend ${LLVM_LIBS})
target_include_directories(optilearn_llvm SYSTEM PUBLIC ${LLVM_INCLUDE_DIRS})
target_compile_options(optilearn_llvm PUBLIC ${LLVM_DEFINITIONS_LIST})
optilearn_warnings(optilearn_llvm)

add_executable(optilearn src/driver/main.cpp src/driver/selector.cpp)
target_link_libraries(optilearn PRIVATE optilearn_llvm)
target_compile_definitions(optilearn PRIVATE
  OPTILEARN_VERSION="${PROJECT_VERSION}"
  OPTILEARN_DEFAULT_CONFIG="${CMAKE_CURRENT_SOURCE_DIR}/config/pipelines.json"
  OPTILEARN_DEFAULT_MODEL="${CMAKE_CURRENT_SOURCE_DIR}/ml/models/model.json"
  OPTILEARN_SELECTOR="${CMAKE_CURRENT_SOURCE_DIR}/ml/selector.py")
optilearn_warnings(optilearn)

if(BUILD_TESTING)
  add_executable(lexer_test tests/unit/lexer_test.cpp)
  target_link_libraries(lexer_test PRIVATE optilearn_frontend)
  optilearn_warnings(lexer_test)
  add_test(NAME lexer_contract COMMAND lexer_test)
  add_executable(frontend_test tests/unit/frontend_test.cpp)
  target_link_libraries(frontend_test PRIVATE optilearn_frontend)
  optilearn_warnings(frontend_test)
  add_test(NAME frontend_contract COMMAND frontend_test)

  find_package(Python3 3.12 REQUIRED COMPONENTS Interpreter)
  add_test(NAME driver_contract COMMAND "${Python3_EXECUTABLE}"
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/test_driver.py" "$<TARGET_FILE:optilearn>")
  set_tests_properties(driver_contract PROPERTIES
    ENVIRONMENT "OPTILEARN_EXPECTED_VERSION=${PROJECT_VERSION}")

  add_executable(llvm_smoke tests/unit/llvm_smoke.cpp)
  target_link_libraries(llvm_smoke PRIVATE optilearn_llvm)
  optilearn_warnings(llvm_smoke)
  add_test(NAME llvm_api_smoke COMMAND llvm_smoke)
endif()
