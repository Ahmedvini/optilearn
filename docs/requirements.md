# OptiLearn project scope (T01)

The project owner chose to develop OptiLearn independently of the CSC 113
assignment and is maintaining it individually. The engineering requirements come from the owner's direction and
the [project specification](project-spec.md). The roadmap uses relative weeks.

Build a C++17 compiler for [OptiLang v1](language-spec.md) with Flex, GNU Bison,
an owned AST, semantic checks, and an LLVM 18 backend. Deliver a fixed-pipeline
compiler and correctness tests first. Add a Python/scikit-learn selector that
chooses among validated O1, O2 and O3 pipelines and falls back to O2 when
selection fails. Keep the fixed-pipeline compiler usable without Python.

The project deliverables are source and build instructions, compiler and
selector tests, a reproducible benchmark and evaluation workflow, and a report
and demo based on actual measurements. Compare with fixed O2/O3 and an
equal-budget random policy on unseen program families. Record failures,
regressions and measurement limitations.

Repository licensing is undecided. The owner reviews the acceptance evidence.
