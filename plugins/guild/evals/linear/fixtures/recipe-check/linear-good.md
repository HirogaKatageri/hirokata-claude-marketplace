# Linear page for the recipe check tests

This page is a small copy of the layout of `linear.md`. It is clean: the check finds no defect in it.

## 0. Setup

### 0.1 Names

Out of scope for the check: sections 0 and 1 are not read, except the title expression of 1.7.

## 1. Model

### 1.7 The Document title grammar

```regex
^\[(business|technical|decision|research|runbook|reference)\]\[([a-z0-9-]+(?:, [a-z0-9-]+)*)\] (\S.*)$
```

## 2. The tool split

Orca does the issue work, for example `orca linear create`. The Linear MCP does the rest, for example
`save_project`. The states are `Planned`, `Done` and `Canceled`.

## 3. Mechanics

### 3.1 Reading

The recipes below follow the layout rule of section 4.

## 4. Recipes

### 4.1 Create an issue

```bash
orca linear create --team '<team>' --title 'A plan' --label kind-build --label capability-svelte --label '<label_kind_fix>' --json
```

Returns: the identifier of the new issue.

### 4.2 Set a status

```bash
orca linear status set <PLAN> --to '<status_done>' --json
```

Returns: the new state.

### 4.3 Add a comment

```bash
orca linear comment add <PLAN> --body-file - --json <<'EOF'
guild:log <agent> <time> <text>
EOF
```

Returns: the id of the comment.

### 4.4 Set the labels

```bash
orca linear label set <PLAN> --label '<label_kind_build>' --label review-finding --label severity-major
```

Returns: the labels now on the issue.

### 4.5 Relate two issues

```bash
orca linear relation add <PLAN> <REQ> --type blocks
```

Returns: the relation.

### 4.6 List the issues

```bash
orca linear list-issues --team '<team>' --state '<status_todo>' --label source-review --json
```

Returns: the issues, with state and labels.

### 4.7 Read one issue

```bash
orca linear issue <PLAN> --comments --relations --json | python3 -I scripts/linear_board.py
```

Returns: the issue, its comments and its relations.

### 4.8 A project call

```json
save_project {"name": "A project", "state": "Planned"}
```

Returns: the project.

### 4.9 A comment on a project

```json
save_comment {"projectId": "<project>", "body": "guild:approved <agent> <time> user"}
```

Returns: the comment.

### 4.10 A comment on an initiative

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:closed <agent> <time> <text>"}
```

Returns: the comment.

### 4.11 A recipe with prose only

Nothing is called here. The owner reads the dashboard and decides.

### 4.12 A sample comment and a shell line

```sh
python3 -I scripts/linear_board.py < board.json
```

A sample comment line:

```text
guild:claim developer-svelte 2026-12-10T09:00:00Z
```

### 4.16 Doc write

```json
save_document {"projectId": "<project>", "title": "<title>", "content": "Status: current"}
```

Returns: the Document.

A worked example title:

```text
[decision][auth, sessions] Session store
```
