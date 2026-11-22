# Course requirements and scope confirmation (T01)

[#1](https://github.com/Ahmedvini/optilearn/issues/1) is open pending
confirmation that OptiLearn is eligible for submission in CSC 113 and review
by both teammates.

## Evidence

- CSC 113 Lecture 2, *Language Design*, slides 88–89, describes a staged
  compiler project that translates Cool to MIPS and requires no optimizations.
  The local source is `../lecs/Lecture2_Language_Design_and_Cool.pdf`, relative
  to the repository root. The deck credits Stanford CS143, so the current
  assignment brief or instructor needs to confirm whether those slides govern
  this submission.
- The supplied [project specification](project-spec.md) proposes an OptiLang
  compiler with a C++ Flex/Bison frontend, custom AST and semantic analysis,
  LLVM backend, and Python/scikit-learn for optimization selection. Its initial
  language uses integers, local variables, control flow and functions. The
  [language draft](language-spec.md) records deferred features. The design uses
  LLVM for native code generation and keeps fixed compilation independent of
  the model. Sections 13–15 define a two-person plan over 12 relative weeks
  and a 40-task backlog. The evaluation compares fixed O2/O3, equal-budget
  random selection and ML selection on held-out program families.
- GitHub lists a pending repository invitation for `Habibamohamed2006`.
  The account is verified and repository assignment eligibility is pending.

## Pending course and team decisions

- Can OptiLang and LLVM be submitted in place of Cool and MIPS? Confirm the
  required language features, backend target, compiler stages and algorithms.
- Are Flex/Bison and generated parser code, LLVM/Clang, and Python/scikit-learn
  permitted for the submission?
- What artifacts must be submitted? Confirm the required source, build and test
  evidence, report and demo formats, submission channel and final deadline.
- What are the project start date, each teammate's availability, and the rules
  for collaboration, attribution, AI assistance and external code?
- When will the pending repository invitation be accepted, and which repository
  license do the authors want?

Record the assignment brief or instructor response, its date, and both
teammates' review dates in this document. The team needs to resolve the language
and backend decision before accepting T02, T05 and T08. Setup verification and
interface drafts can proceed while that decision is pending.
