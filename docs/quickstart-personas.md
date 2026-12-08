# Quickstart: Role vs Primer vs Both

You don't need `<context_primer>` on every single prompt. Here is a practical guide based on what actually worked in our 16-case benchmark.

## When a plain industry role is enough

If your prompt is a single-shot troubleshooting question and you already pasted the exact error, config, and constraints, a simple role line (`You are a <role> specializing in <domain>.`) is usually plenty. In our `real_ops_debugging` cohort, `Industry Role` won 2 of 4 cases and hit 100% of objective checks.

## When to use `Context Primer` alone

Use `python3 -m prompt_primer "<prompt>"` when:

- You are in a **multi-turn debugging session** where the model keeps forgetting constraints or re-suggesting things you already ruled out (`Context Primer` won 3 of 4 multi-turn drift cases).
- You want tight **scope discipline** without extra fluff (`Context Primer` led all four conditions on scope at 3.81/5 and overall composite at 3.75/5).
- Your prompt might contain a **flawed premise** or security trap where you want the model focused on domain pitfalls and verification.

## When to combine them (`--with-role`)

Use `python3 -m prompt_primer --with-role "<prompt>"` when:

- Your prompt is **underspecified** (for example, "add password reset to my FastAPI app" or "fix this React search race condition") and you want both the specialist framing and the domain checklist.
- In our `underspecified_dev` cohort, `Role + Primer` won 3 of 4 cases with a 4.00/5 composite score, beating `Industry Role` alone (0 wins, 3.25/5).

## When to skip both

If you are asking a quick lookup, formatting text, or writing a simple one-liner where the prompt already says everything needed, skip the primer and just send the raw prompt.
