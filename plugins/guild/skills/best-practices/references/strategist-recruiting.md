# When no agent can run a plan

Load this in Step 3 of the strategist, when the work needs a capability no agent declares.

## What to do

1. **Write the plan with the true capability anyway.** Do not bend the plan to fit an agent
   that exists. A Rust plan that says `implement` only would be handed to a developer who
   cannot do it.
2. **Check the roster for that exact word:** read the `capabilities:` list of each agent file. An
   agent covers the plan only when it declares every word of it (for example both `implement` and
   `rust`). No such agent means nobody covers that set.
3. **Report the gap** as a roster gap in your final message, one line per missing word:

   ```
   Roster gap: PLAN-021 needs "rust". No agent declares it.
     Suggest: an agent file declaring capabilities [implement, rust].
   ```

That is all. The plan stays as written, and the project stays `draft`. A project with a plan
nobody can run is never proposed to the user. The user decides whether to add an agent or
change the plan.

## What not to do

- **Never write an agent file.** Adding a member to the guild is the user's decision.
- **Never hand the plan to a near match** to get around the gap. Only an agent that covers every capability may run it.
- **Never drop a required word** to make the match succeed. The gap is the information the
  user needs.

## Spelling

A capability is matched exactly. Use lowercase letters, digits and hyphens only (the schema
refuses anything else). Before inventing a word, check the roster for one that already means
the same thing. `test-authoring` and `test-writing` would be two words that never match each other.
