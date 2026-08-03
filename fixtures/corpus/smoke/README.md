# Offline corpus smoke

`feasible-triangle.system.xml` and `.pdb` are ConstraintGuard-authored CC0-1.0
fixtures. Together with the existing authored `degenerate-linear` and
`impossible-triangle` OpenMM fixtures, they exercise adapter-to-native-core
pass, warning, and failure paths without network access.

These three fixtures are controlled tests. They never count toward the
100-system valid-public denominator.
