# Changelog

## Unreleased

- Stream weighted UV projections instead of holding six projected atlases, masks and boundary maps. Fully overlapping views now contribute; existing renders may differ. Camera counts and weights are checked before projection.
- Reject nonlocal mesh/label inputs and meshes with no usable faces. OBJ painting no longer uses external material libraries; supply a self-contained mesh and a reference.
- Add a generated 512-triangle canister and transparent reference, standalone benchmark, CPU checks and a separate Windows setup helper. Correct the wrapper revision in both languages.
- Re-import the updated workflow and update the custom node folder together. Previously saved graphs using the upstream bake node are not automatically migrated.
