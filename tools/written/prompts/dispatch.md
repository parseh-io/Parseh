# How each agent is started

One agent per file, with the Agent tool, `subagent_type: general-purpose`. At most four writers and two checkers at
once. Each agent's tokens (the task's `subagent_tokens`) go into the band's line of the token count given to
`intake.py --tokens writers=N,checkers=M`. **The model is checked, not assumed**: `sonnet` and `opus` are names that
move, so the first agent of each kind of a day is opened in its own transcript and its `model` read there: it must be
the one `common.WRITER` / `common.CHECKER` names (Claude Sonnet 5.6 and Claude Opus 5.6 since a0.8.11). Each agent's tool record is read when it ends: Read and Write only.

**Writer** (model `sonnet`, effort `low`), for `<work>/<code>-bNN.w<k>.txt`:

> Read <work>/<code>-bNN.w<k>.txt and do exactly what it says. It is your whole task. Use only the Read tool for the
> input file and the Write tool for the output file it names; no Bash, no script: write the entries yourself. When
> done, reply with one line: the number of entries written.

**Checker** (model `opus`, effort `low`), for `<work>/<code>-bNN.c<k>.txt`:

> Read <work>/<code>-bNN.c<k>.txt and do exactly what it says. It is your whole task. Use only the Read tool for the
> input file and the Write tool for the output file it names; no Bash, no script. Read the whole input file (in parts
> if it is long) and give a verdict for every item, each with its number k. Before you end, check that every k from 1
> to the stated count has a verdict and add any missing one. When done, reply with one line: the number of verdicts
> written.
