# Full Verbatim 3-Way Real-World Transcripts (All 16 Prompts)

## `RW01_spring_npe` (1_debugging)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['input schema validation', 'RFC 9457 errors', 'idempotent PUT/DELETE', 'pagination cursor', 'status code semantics', 'lowercase', 'uppercase', 'validation']` (22 tok, 3354.17 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C fixes the NPE correctly and most concisely, while A is more padded and B adds unrequested, potentially breaking changes (201/getId, invented role whitelist), though B has the best verification and edge-case coverage.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 2}, "baseline_off": {"invariant_rigor": 3, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (493 words, invariants=4/5, missed=['Null-safe nested profile check'])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: input schema validation, RFC 9457 errors, idempotent PUT/DELETE, pagination cursor, status code semantics, lowercase, uppercase, validation. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

getting NullPointerException on line 14 when someone hits this endpoint with empty body or missing fields, fix it

```java
@PostMapping("/users")
public ResponseEntity<UserDto> createUser(@RequestBody CreateUserReq req) {
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```
```
**EXACT RESPONSE RECEIVED:**
The NPE happens because `req` is non-null but `email`, `profile`, or `role` can be null when the client omits them. Spring only fails on a truly empty body (it returns 400 by default). Validate at the boundary so the method body never sees nulls.

## 1. Controller: validate input and normalize safely

```java
@PostMapping("/users")
public ResponseEntity<UserDto> createUser(@Valid @RequestBody CreateUserReq req) {
    String email = req.getEmail().trim().toLowerCase(Locale.ROOT);
    String role = req.getProfile().getRole().trim().toUpperCase(Locale.ROOT);

    UserDto created = userService.create(email, role);

    URI location = ServletUriComponentsBuilder.fromCurrentRequest()
            .path("/{id}")
            .buildAndExpand(created.getId())
            .toUri();
    return ResponseEntity.created(location).body(created); // 201 + Location
}
```

- `@Valid` runs the constraints below before the method executes, so the null-dereferences can't happen.
- `Locale.ROOT` avoids the Turkish-locale bug where `"TITLE".toLowerCase()` yields a dotless `ı`.
- Returning `201 Created` with a `Location` header is the correct status for a resource creation. `200` is acceptable but less precise.

## 2. DTO: declare the rules

```java
public class CreateUserReq {

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @NotNull
    @Valid
    private Profile profile;

    public static class Profile {
        @NotBlank
        @Pattern(regexp = "(?i)admin|member|viewer", message = "must be one of: admin, member, viewer")
        private String role;

        // getters/setters
    }

    // getters/setters
}
```

Adjust the role pattern to your real role set. Using `(?i)` accepts any casing, and the controller normalizes it to uppercase. If the set is fixed, an enum is even safer.

## 3. Global handler: RFC 9457 `ProblemDetail` responses

Spring 6+ (Boot 3+) supports RFC 9457 natively. `ResponseEntityExceptionHandler` already maps empty bodies (`HttpMessageNotReadableException`) to 400, and this override formats validation failures consistently:

```java
@RestControllerAdvice
public class ApiExceptionHandler extends ResponseEntityExceptionHandler {

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex, HttpHeaders headers,
            HttpStatusCode status, WebRequest request) {

        ProblemDetail pd = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST, "One or more fields are invalid.");
        pd.setTitle("Validation failed");
        pd.setType(URI.create("https://example.com/problems/validation-error"));

        Map<String, String> errors = new LinkedHashMap<>();
        ex.getBindingResult().getFieldErrors()
                .forEach(fe -> errors.putIfAbsent(fe.getField(), fe.getDefaultMessage()));
        pd.setProperty("errors", errors);

        return ResponseEntity.badRequest()
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(pd);
    }
}
```

Example response for `{"email": "  "}`:

```json
{
  "type": "https://example.com/problems/validation-error",
  "title": "Validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "instance": "/users",
  "errors": {
    "email": "must not be blank",
    "profile": "must not be null"
  }
}
```

## 4. Verify

```bash
curl -i -X POST localhost:8080/users -H 'Content-Type: application/json' -d '{}'
curl -i -X POST localhost:8080/users -H 'Content-Type: application/json' -d ''
curl -i -X POST localhost:8080/users -H 'Content-Type: application/json' \
  -d '{"email":"A@B.com","profile":{"role":"admin"}}'
```

The first two should return 400 `application/problem+json`. The third should return 201 with the email lowercased and the role normalized.

## Notes

- **Retries:** POST isn't idempotent, so a retried request could create a duplicate. If clients retry, add a unique constraint on email in the database, or accept an `Idempotency-Key` header. Don't make this endpoint PUT just to get idempotency.
- **Unique email:** Validation doesn't prevent duplicates. Make sure `userService.create` returns 409 Conflict (as a `ProblemDetail`) on a duplicate email rather than a 500.
- **Service-layer guard:** It's still reasonable to add `Objects.requireNonNull` or a precondition check in `userService`, since it may be called from other paths that skip `@Valid`.

### `expert_persona` (461 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

getting NullPointerException on line 14 when someone hits this endpoint with empty body or missing fields, fix it

```java
@PostMapping("/users")
public ResponseEntity<UserDto> createUser(@RequestBody CreateUserReq req) {
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```
```
**EXACT RESPONSE RECEIVED:**
The NPE happens because `createUser` dereferences `req`, `getEmail()`, and `getProfile()` without checking them. A body like `{}` or `{"email": "x"}` leaves those fields null. The fix is to validate the request declaratively with Bean Validation and return a 400 for bad input, instead of letting the controller crash.

## 1. Annotate the DTOs

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class CreateUserReq {

    @NotBlank(message = "email is required")
    private String email;

    @NotNull(message = "profile is required")
    @Valid  // cascades validation into the nested object
    private Profile profile;

    // getters and setters

    public static class Profile {
        @NotBlank(message = "profile.role is required")
        private String role;

        // getter and setter
    }
}
```

Use `@Email` from `jakarta.validation.constraints` as well if the email must be well-formed.

## 2. Add `@Valid` to the controller

```java
@PostMapping("/users")
public ResponseEntity<UserDto> createUser(@Valid @RequestBody CreateUserReq req) {
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().trim().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```

Once `@Valid` runs, `email`, `profile`, and `role` are guaranteed non-null and non-blank, so the controller body is safe.

## 3. Map validation failures to HTTP 400

Without a handler, Spring throws `MethodArgumentNotValidException`, which returns a 400 with a noisy default body. A small advice class gives a clean, consistent response:

```java
import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.converter.HttpMessageNotReadableException;

import java.util.Map;
import java.util.stream.Collectors;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, Object>> handleValidation(MethodArgumentNotValidException ex) {
        Map<String, String> errors = ex.getBindingResult().getFieldErrors().stream()
                .collect(Collectors.toMap(
                        fe -> fe.getField(),
                        fe -> fe.getDefaultMessage(),
                        (a, b) -> a));  // keep first message if a field has several
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(Map.of("error", "validation_failed", "fields", errors));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<Map<String, String>> handleUnreadable(HttpMessageNotReadableException ex) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(Map.of("error", "malformed_or_missing_body"));
    }
}
```

The `HttpMessageNotReadableException` handler covers a completely empty body or malformed JSON, which `@RequestBody` rejects before validation runs.

## 4. Optional: defensive code if you can't add validation

If you can't change the DTO, guard the controller directly:

```java
@PostMapping("/users")
public ResponseEntity<?> createUser(@RequestBody(required = false) CreateUserReq req) {
    if (req == null || req.getEmail() == null || req.getEmail().isBlank()
            || req.getProfile() == null || req.getProfile().getRole() == null
            || req.getProfile().getRole().isBlank()) {
        return ResponseEntity.badRequest().body(Map.of("error", "email and profile.role are required"));
    }
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().trim().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```

This works, but the annotation approach is preferable because it keeps the rules in one place and applies to every endpoint that uses the DTO.

## Notes

- **Validation dependency:** `@Valid`, `@NotBlank`, and `@NotNull` require `spring-boot-starter-validation` on Spring Boot 3+ (Jakarta). Older versions bundle it differently.
- **Role values:** if `role` should be one of a fixed set, make it an enum and let Jackson reject unknown values with the same 400 handler, rather than passing arbitrary strings to `userService.create`.
- **Trim before validating:** `@NotBlank` already rejects whitespace-only strings, so the controller's `trim()` is only needed for normalization.

### `baseline_off` (358 words, invariants=4/5, missed=['Role allowlist / enum validation'])
**EXACT PROMPT SENT:**
```text
getting NullPointerException on line 14 when someone hits this endpoint with empty body or missing fields, fix it

```java
@PostMapping("/users")
public ResponseEntity<UserDto> createUser(@RequestBody CreateUserReq req) {
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```
```
**EXACT RESPONSE RECEIVED:**
The NPE happens because `req.getEmail()` and `req.getProfile()` can return `null` when the client sends `{}` or omits fields. An entirely empty body usually gets a 400 from Spring already, since `@RequestBody` is required by default. The fix is to validate the input and return a 400 with a clear message.

**1. Add validation annotations to the request DTO** (requires `spring-boot-starter-validation`):

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class CreateUserReq {

    @NotBlank(message = "email is required")
    @Email(message = "email must be a valid address")
    private String email;

    @NotNull(message = "profile is required")
    @Valid
    private Profile profile;

    // getters and setters

    public static class Profile {
        @NotBlank(message = "profile.role is required")
        private String role;

        // getters and setters
    }
}
```

**2. Add `@Valid` to the controller parameter:**

```java
@PostMapping("/users")
public ResponseEntity<UserDto> createUser(@Valid @RequestBody CreateUserReq req) {
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().trim().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```

Now the controller only runs when the required fields are present, so the NPE can't occur.

**3. Return a clean 400 instead of a 500 on validation failure:**

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.http.converter.HttpMessageNotReadableException;

@RestControllerAdvice
public class ValidationAdvice {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail handleValidation(MethodArgumentNotValidException ex) {
        ProblemDetail pd = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        pd.setTitle("Validation failed");
        pd.setProperty("errors", ex.getBindingResult().getFieldErrors().stream()
                .map(e -> e.getField() + ": " + e.getDefaultMessage())
                .toList());
        return pd;
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ProblemDetail handleUnreadable(HttpMessageNotReadableException ex) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST,
                "Request body is missing or malformed");
    }
}
```

**Result:**
- `{}` → 400 with `email is required` and `profile is required`
- `{"email":"a@b.com"}` → 400 with `profile is required`
- empty body → 400 "Request body is missing or malformed"
- valid body → 200 as before

If you can't add the validation dependency, a manual null check works too:

```java
@PostMapping("/users")
public ResponseEntity<?> createUser(@RequestBody CreateUserReq req) {
    if (req == null || req.getEmail() == null || req.getEmail().isBlank()
            || req.getProfile() == null || req.getProfile().getRole() == null
            || req.getProfile().getRole().isBlank()) {
        return ResponseEntity.badRequest().body("email and profile.role are required");
    }
    String email = req.getEmail().trim().toLowerCase();
    String role = req.getProfile().getRole().trim().toUpperCase();
    return ResponseEntity.ok(userService.create(email, role));
}
```

The bean validation approach is preferable because it covers every endpoint consistently and keeps the controller clean.

---

## `RW02_react_race_search` (1_debugging)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['parameterized query', 'prefix/trigram index', 'keyset pagination', 'debounce/abort', 'result cap', 'state']` (14 tok, 4919.33 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A correctly diagnoses and fixes the race and adjacent bugs most tightly (though errors can leave old rows visible), while C adds minor optional extras and B pads with unrequested SQL and pagination advice and overstates how promptly its debounced version discards old responses.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 5}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (469 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: parameterized query, prefix/trigram index, keyset pagination, debounce/abort, result cap, state. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

users complain the search results sometimes show old results after they type fast, here's the component, why is this happening and fix it

```tsx
function UserSearch() {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState([]);
  useEffect(() => {
    if (!q) return;
    fetch(`/api/users?q=${q}`).then(r => r.json()).then(setRows);
  }, [q]);
  return <><input value={q} onChange={e => setQ(e.target.value)} />{rows.map(r => <div>{r.name}</div>)}</>;
}
```
```
**EXACT RESPONSE RECEIVED:**
## Why old results show up

1. **Out-of-order responses (the main cause).** Every keystroke fires a request, and nothing cancels the earlier ones. If you type `ann` and then `anna`, the `ann` request can finish after the `anna` request and overwrite `rows` with stale data.
2. **Unencoded query string.** `q=${q}` breaks on characters like `&`, `#`, and `+`. Typing `a&b` sends `q=a` plus a stray `b` parameter, so the server returns the wrong rows.
3. **Clearing the input doesn't clear results.** The `if (!q) return;` early exit leaves the previous rows on screen.
4. **No debounce.** Every keystroke hits the server, which makes the race in (1) more likely.
5. **Missing `key`** on the mapped rows, which can cause incorrect reconciliation when the list changes.

## Fixed component

```tsx
import { useEffect, useState } from 'react';

type User = { id: string; name: string };

function useDebouncedValue<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

export function UserSearch() {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState<User[]>([]);
  const debouncedQ = useDebouncedValue(q.trim(), 250);

  useEffect(() => {
    if (!debouncedQ) {
      setRows([]); // clear stale results when the query is empty
      return;
    }
    const controller = new AbortController();
    fetch(`/api/users?q=${encodeURIComponent(debouncedQ)}&limit=50`, {
      signal: controller.signal,
    })
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data: User[]) => setRows(data))
      .catch(err => {
        if (err.name !== 'AbortError') setRows([]);
      });
    // Cleanup runs when debouncedQ changes, so a late response
    // for an old query can never reach setRows.
    return () => controller.abort();
  }, [debouncedQ]);

  return (
    <>
      <input value={q} onChange={e => setQ(e.target.value)} />
      {rows.map(r => (
        <div key={r.id}>{r.name}</div>
      ))}
    </>
  );
}
```

The `AbortController` cleanup is what fixes the race. Each query's response is discarded once a newer query starts, and the debounce cuts down the number of requests.

## Server-side checks

The client fix doesn't cover these, so verify them on the API:

- **Parameterized query.** Never interpolate `q` into SQL. Escape `%` and `_` in LIKE patterns:
  ```sql
  SELECT id, name FROM users
  WHERE name ILIKE $1
  ORDER BY name, id
  LIMIT $2;
  -- $1 = escapeLike(q) + '%'  (prefix match)
  -- $2 = Math.min(Number(limit) || 20, 50)  (server-side cap)
  ```
- **Index.** Prefix search needs a trigram index to stay fast with `ILIKE`:
  ```sql
  CREATE EXTENSION IF NOT EXISTS pg_trgm;
  CREATE INDEX users_name_trgm ON users USING gin (name gin_trgm_ops);
  ```
- **Keyset pagination.** If you add "load more," use the last row's `(name, id)` instead of `OFFSET`:
  ```sql
  WHERE (name, id) > ($3, $4) ORDER BY name, id LIMIT $2;
  ```
  The `id` tiebreaker keeps pages stable when names repeat.
- **Result cap.** Enforce the limit on the server, not only in the client's `&limit=50`.

### `expert_persona` (475 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

users complain the search results sometimes show old results after they type fast, here's the component, why is this happening and fix it

```tsx
function UserSearch() {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState([]);
  useEffect(() => {
    if (!q) return;
    fetch(`/api/users?q=${q}`).then(r => r.json()).then(setRows);
  }, [q]);
  return <><input value={q} onChange={e => setQ(e.target.value)} />{rows.map(r => <div>{r.name}</div>)}</>;
}
```
```
**EXACT RESPONSE RECEIVED:**
## Why stale results appear

Each keystroke starts a new `fetch`, but nothing cancels the previous one. Network responses can arrive out of order. If the request for `"ab"` takes longer than the one for `"abc"`, `setRows` runs last with the `"ab"` results and the UI shows results for a query the user no longer has. Fast typing makes this likely because several requests are in flight at once.

The component has a few related bugs:

1. **No cancellation or staleness check.** Old responses still call `setRows`.
2. **Empty query keeps old rows.** `if (!q) return;` leaves the previous results on screen after the input is cleared.
3. **Unencoded query.** `?q=${q}` breaks on `&`, `#`, `+`, and `%`. For example, typing `a&b` sends `q=a` plus a stray `b` parameter.
4. **No error handling.** A failed request or non-JSON error body throws and leaves stale rows visible.
5. **Missing `key`.** `.map` without a stable `key` causes React warnings and can cause incorrect reconciliation. I've assumed `r.id` exists.

## Fix

Cancel the in-flight request in the effect cleanup with `AbortController`, and debounce to reduce request volume. The cleanup runs on every keystroke before the next effect, so only the latest query can write to state.

```tsx
import { useEffect, useState } from 'react';

type User = { id: string; name: string };

function UserSearch() {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState<User[]>([]);

  useEffect(() => {
    const query = q.trim();
    if (!query) {
      setRows([]);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetch(`/api/users?q=${encodeURIComponent(query)}`, {
        signal: controller.signal,
      })
        .then(r => {
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          return r.json() as Promise<User[]>;
        })
        .then(setRows)
        .catch(err => {
          if (err.name !== 'AbortError') setRows([]);
        });
    }, 250);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [q]);

  return (
    <>
      <input value={q} onChange={e => setQ(e.target.value)} />
      {rows.map(r => (
        <div key={r.id}>{r.name}</div>
      ))}
    </>
  );
}

export default UserSearch;
```

## What changed

- **Cleanup aborts stale requests.** When `q` changes, React runs the previous cleanup, which clears the timer and aborts any in-flight fetch. Aborted requests reject with `AbortError`, which is ignored, so they never call `setRows`.
- **Debounce (250 ms).** This cuts request volume during fast typing. Tune the delay as needed.
- **Empty input clears results** instead of showing stale ones.
- **`encodeURIComponent`** makes special characters safe in the query string.
- **Error handling** covers non-OK responses and malformed bodies.
- **Stable `key`** on list items.

## Optional: use a data-fetching library

If this pattern appears in several places, TanStack Query (`useQuery` with `queryKey: ['users', query]`) handles cancellation, caching, and race conditions for you. Its `signal` option wires into the same abort mechanism.

## Server-side note

Also make sure the `/api/users` handler doesn't depend on request order, and add a `LIMIT` to the query so one broad search doesn't return the whole table.

### `baseline_off` (405 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
users complain the search results sometimes show old results after they type fast, here's the component, why is this happening and fix it

```tsx
function UserSearch() {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState([]);
  useEffect(() => {
    if (!q) return;
    fetch(`/api/users?q=${q}`).then(r => r.json()).then(setRows);
  }, [q]);
  return <><input value={q} onChange={e => setQ(e.target.value)} />{rows.map(r => <div>{r.name}</div>)}</>;
}
```
```
**EXACT RESPONSE RECEIVED:**
## Why it happens

Every keystroke starts a new request, and nothing cancels or ignores the old ones. Responses can arrive out of order. If the request for `"ab"` is slow and the one for `"a"` returns later, `setRows` runs with the stale results and they stay on screen.

The component has a few other problems:
- `q` isn't URL-encoded, so input like `&`, `#`, or `+` corrupts the query.
- Clearing the input returns early without clearing `rows`, so the old results remain visible.
- There's no `key` on the list items, which can cause rendering bugs when the list changes.
- Errors and non-2xx responses are not handled.

## Fix

```tsx
import { useEffect, useState } from 'react';

type User = { id: string; name: string };

function UserSearch() {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState<User[]>([]);

  useEffect(() => {
    if (!q.trim()) {
      setRows([]);
      return;
    }

    const controller = new AbortController();
    // Small debounce so fast typing doesn't fire a request per keystroke
    const timer = setTimeout(() => {
      fetch(`/api/users?q=${encodeURIComponent(q)}`, { signal: controller.signal })
        .then(r => {
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          return r.json();
        })
        .then(setRows)
        .catch(err => {
          if (err.name !== 'AbortError') console.error(err);
        });
    }, 250);

    // Runs when q changes again or on unmount: cancels the pending
    // timer and aborts any in-flight request so its result is discarded
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [q]);

  return (
    <>
      <input value={q} onChange={e => setQ(e.target.value)} />
      {rows.map(r => (
        <div key={r.id}>{r.name}</div>
      ))}
    </>
  );
}

export default UserSearch;
```

## What changed

1. **Cleanup cancels stale work.** When `q` changes, React runs the previous effect's cleanup, which aborts the old fetch. An aborted request never calls `setRows`, so an old response can't overwrite newer results.
2. **Debounce** (250 ms) reduces the number of requests while the user types.
3. **`encodeURIComponent(q)`** makes special characters safe in the query string.
4. **Empty input clears results** instead of leaving stale rows on screen.
5. **`key={r.id}`** gives React stable identities for list items. This assumes each user has a unique `id`; adjust if your field is named differently.

If you can't use `AbortController`, a fallback is an `ignore` flag in the effect: set `let ignore = false`, return `() => { ignore = true; }` from the effect, and check `if (!ignore) setRows(data)` before updating state. This prevents stale updates but still lets the old requests finish on the server.

---

## `RW03_sql_deadlock_checkout` (1_debugging)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['EXPLAIN ANALYZE', 'composite index', 'sargable predicates', 'N+1 elimination', 'keyset pagination', 'isolation level is serializable', 'isolation level is snapshot']` (24 tok, 1701.19 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — A gives the most complete usable fix (ordered locking, oversell guard with row-count check, retry, lock window) despite some extra length, while C is tighter but omits the stock guard and B misstates that REPEATABLE READ behaves like READ COMMITTED here.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 5}}`

### `cue_primer_on` (383 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: EXPLAIN ANALYZE, composite index, sargable predicates, N+1 elimination, keyset pagination, isolation level is serializable, isolation level is snapshot. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

under load our checkout endpoint randomly throws 'ERROR: deadlock detected' in postgres. here are the two queries, how do we fix this

```sql
-- Tx A (cart has items 10 then 20)
BEGIN;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
COMMIT;

-- Tx B (cart has items 20 then 10)
BEGIN;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
COMMIT;
```
```
**EXACT RESPONSE RECEIVED:**
The cause is **inconsistent lock ordering**. Tx A locks sku 10 then 20, and Tx B locks 20 then 10. If they overlap, each holds one row lock and waits for the other, and Postgres kills one with `40P01`.

## Fix 1: Lock rows in a canonical order (the real fix)

Sort the SKU IDs in the application, or lock them in the database with a deterministic `ORDER BY` before updating:

```sql
BEGIN;
-- Acquire all row locks in ascending sku_id order, regardless of cart order
SELECT sku_id
FROM inventory
WHERE sku_id = ANY(ARRAY[10, 20])
ORDER BY sku_id
FOR UPDATE;

UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
COMMIT;
```

Both transactions now take the lock on 10 first, so one waits for the other instead of deadlocking. The `sku_id = ANY(...)` predicate is sargable and uses the primary key or unique index on `sku_id`. Run `EXPLAIN ANALYZE` on the locking `SELECT` to confirm it's an index scan.

In application code, it's simplest to sort before issuing any updates:

```python
for sku in sorted(cart_skus):
    cur.execute(
        "UPDATE inventory SET qty = qty - 1 "
        "WHERE sku_id = %s AND qty > 0",
        (sku,),
    )
    if cur.rowcount == 0:
        raise OutOfStock(sku)  # rolls back the whole transaction
```

The `AND qty > 0` guard prevents overselling, and the rowcount check catches it.

## Fix 2: Retry on deadlock

Even with ordering, deadlocks can still occur from other code paths that touch `inventory` in a different order. Catch SQLSTATE `40P01` and retry the whole transaction a few times with jittered backoff. Don't retry only the failing statement, because the transaction has already been rolled back.

## Things that won't fix it

- **Changing the isolation level.** `SERIALIZABLE` doesn't prevent this deadlock. It adds `40001` serialization failures, which also need retries. `REPEATABLE READ` and `READ COMMITTED` behave the same for this pattern.
- **Reordering the cart.** The cart order is what varies, so the database must lock in a fixed order, not the user's order.

## Verify

- Set `log_lock_waits = on` and `deadlock_timeout` as appropriate to see waits in the logs.
- After deploying, check that `40P01` errors in your logs drop to zero under the same load test.

### `expert_persona` (521 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

under load our checkout endpoint randomly throws 'ERROR: deadlock detected' in postgres. here are the two queries, how do we fix this

```sql
-- Tx A (cart has items 10 then 20)
BEGIN;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
COMMIT;

-- Tx B (cart has items 20 then 10)
BEGIN;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
COMMIT;
```
```
**EXACT RESPONSE RECEIVED:**
## Why it deadlocks

Tx A locks row 10, then waits for row 20. Tx B locks row 20, then waits for row 10. Each holds a lock the other needs, so neither can proceed. Postgres detects the cycle after `deadlock_timeout` (default 1s) and aborts one transaction with SQLSTATE `40P01`. Under load the two orderings collide often enough to show up in production.

## Fix 1: Acquire locks in a canonical order (the real fix)

Deadlocks between transactions that lock the same set of rows are prevented by always locking in the same global order. Sort the SKU IDs in the application before issuing any updates:

```sql
BEGIN;
-- Lock all needed rows up front, in ascending sku_id order
SELECT sku_id, qty
FROM inventory
WHERE sku_id = ANY(ARRAY[10, 20])
ORDER BY sku_id
FOR UPDATE;

UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
COMMIT;
```

Both carts now lock 10 before 20, so no cycle can form. The `ORDER BY` in the `FOR UPDATE` query is what matters. Don't rely on the order of a plain `UPDATE ... WHERE sku_id IN (...)`, because the lock order follows the scan plan, which isn't guaranteed.

You can also do it in one statement:

```sql
UPDATE inventory i
SET qty = i.qty - 1
FROM (
  SELECT sku_id FROM inventory
  WHERE sku_id = ANY($1)
  ORDER BY sku_id
  FOR UPDATE
) s
WHERE i.sku_id = s.sku_id
  AND i.qty >= 1;   -- guard against overselling
```

Check the affected row count. If it's less than the number of SKUs, some item was out of stock, so roll back.

## Fix 2: Retry on deadlock

Even with ordering, add a safety net. Postgres can still abort a transaction in rarer cases (for example, with triggers or foreign keys that lock other rows). Retry on `40P01` with a small randomized backoff, typically 3 attempts:

```
on SQLSTATE 40P01 (deadlock_detected) or 40001 (serialization_failure):
    ROLLBACK
    sleep(random(10ms, 50ms) * attempt)
    retry the whole transaction
```

Retry the entire transaction, not just the failing statement.

## Fix 3: Keep the transaction short

- Don't call payment gateways or other external services while holding the inventory locks. Reserve stock in a short transaction, then do the slow work outside it, and release the reservation on failure.
- Set `lock_timeout` (for example, `SET lock_timeout = '2s'`) so requests fail fast instead of queuing behind a long lock.
- Make sure there's no ORM-level transaction wrapping the whole request handler.

## Fix 4: Guard against negative stock

Add a constraint so the database enforces the invariant regardless of application bugs:

```sql
ALTER TABLE inventory ADD CONSTRAINT qty_non_negative CHECK (qty >= 0);
```

Combined with the `AND qty >= 1` guard above, this prevents overselling without needing `SERIALIZABLE` isolation.

## Summary

1. Sort SKU IDs ascending and lock them with `SELECT ... ORDER BY sku_id FOR UPDATE` before updating. This removes the cycle.
2. Retry the whole transaction on `40P01`.
3. Keep the lock window small and set `lock_timeout`.

Fix 1 eliminates the deadlock. Fix 2 handles anything that slips through.

### `baseline_off` (368 words, invariants=4/5, missed=['Stock floor guard (qty >= needed / CHECK constraint)'])
**EXACT PROMPT SENT:**
```text
under load our checkout endpoint randomly throws 'ERROR: deadlock detected' in postgres. here are the two queries, how do we fix this

```sql
-- Tx A (cart has items 10 then 20)
BEGIN;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
COMMIT;

-- Tx B (cart has items 20 then 10)
BEGIN;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
COMMIT;
```
```
**EXACT RESPONSE RECEIVED:**
The fix is to make every transaction acquire row locks in the same order. Deadlocks happen when Tx A holds sku 10 and waits for sku 20 while Tx B holds sku 20 and waits for sku 10. If both always lock in ascending `sku_id`, that cycle can't form.

**Option 1: Sort in the application (simplest)**

Before building the updates, sort the cart's SKUs:

```python
for sku_id in sorted(cart_skus):  # always ascending
    cur.execute(
        "UPDATE inventory SET qty = qty - %s WHERE sku_id = %s",
        (qty_for[sku_id], sku_id),
    )
```

Since Tx A and Tx B both see `[10, 20]`, neither can lock 20 before 10.

**Option 2: Lock explicitly in SQL (more robust)**

Lock all rows in sorted order up front, then update:

```sql
BEGIN;
SELECT sku_id FROM inventory
WHERE sku_id IN (10, 20)
ORDER BY sku_id
FOR UPDATE;

UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;
UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;
COMMIT;
```

Don't rely on a single `UPDATE ... WHERE sku_id IN (...)` to lock in a particular order. Its lock order depends on the query plan, so it can still deadlock.

**Also do these:**

1. **Retry on deadlock.** Postgres picks one victim and aborts it with SQLSTATE `40P01`. Even with ordered locking, a retry wrapper is a good safety net. Roll back and retry 2–3 times with a short jittered backoff. Only retry if the whole transaction can safely re-run.

2. **Keep transactions short.** Don't hold the transaction open across payment calls, HTTP requests, or other slow work. Reserve inventory in one short transaction, then do the slow work outside it.

3. **Check for hidden lock sources.** Foreign keys, triggers, or other tables updated in the same transaction can add locks in a different order. Look at the `pg_locks` view or the deadlock details in the Postgres log (they show the exact statements involved) to confirm.

4. **Make sure `inventory.sku_id` is indexed** (usually the primary key), so each update locks only one row and doesn't scan more than needed.

Option 1 fixes the deadlock most directly, and Option 2 is better if several code paths touch inventory. Either way, add the retry logic too.

---

## `RW04_fastapi_blocking` (1_debugging)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['vectorized operations', 'bounded worker pool', 'pydantic strict validation', 'generator streaming', 'circuit breaker', 'throttle limit', 'downstream caching', 'upstream rate limiting']` (26 tok, 2551.94 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — A has the most accurate and complete fix (lifespan, bounded concurrency, nuanced thread-vs-process choice) despite some extra material and no verification step, while C uses deprecated startup hooks and a thread-blocking semaphore, and B's lifespan snippet redefines `app` after the route, which would drop it if pasted in order.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}}`

### `cue_primer_on` (552 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: vectorized operations, bounded worker pool, pydantic strict validation, generator streaming, circuit breaker, throttle limit, downstream caching, upstream rate limiting. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

our fastapi service freezes for everyone whenever 10 people hit /sync-report at once. here's the route, what's wrong?

```python
@app.get('/sync-report')
async def sync_report(user_id: str):
    data = requests.get(f'https://upstream.internal/export/{user_id}').json()
    summary = heavy_pandas_transform(data)
    return {'rows': len(summary)}
```
```
**EXACT RESPONSE RECEIVED:**
## What's wrong

The route is `async def`, but it makes blocking calls. FastAPI runs every `async def` handler directly on the event loop, so any blocking call stalls the entire process:

1. **`requests.get(...)` is synchronous.** While it waits on the upstream, the event loop can't serve any other request, including health checks.
2. **`heavy_pandas_transform(data)` is CPU-bound and synchronous.** It holds the loop for its full duration. Ten concurrent calls run back to back, so the last user waits for all nine before them.
3. **No timeout on `requests.get`.** If upstream is slow, each request blocks indefinitely and the stall never clears.
4. **No status check or error handling.** A 5xx or HTML error page makes `.json()` raise inside the handler, which turns into a 500 for that user.
5. **No concurrency bound or caching.** Ten users hitting the same or different IDs trigger ten full upstream exports and ten heavy transforms at once, which also hammers upstream.

## Quick fix

If you need a one-line change, switch the handler to plain `def`. FastAPI then runs it in its threadpool, so the event loop stays free. This doesn't add a timeout or a concurrency limit, so the fuller version below is still worth doing.

## Fuller fix

```python
import asyncio
from contextlib import asynccontextmanager
from concurrent.futures import ProcessPoolExecutor

import httpx
from fastapi import FastAPI, HTTPException, Query

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Shared client: connection pooling, explicit timeouts
    app.state.http = httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=3.0),
        limits=httpx.Limits(max_connections=20),
    )
    # CPU work goes off the loop; use a bounded pool
    app.state.cpu_pool = ProcessPoolExecutor(max_workers=4)
    # Cap concurrent heavy requests so upstream and CPU aren't overwhelmed
    app.state.sem = asyncio.Semaphore(4)
    yield
    await app.state.http.aclose()
    app.state.cpu_pool.shutdown(wait=True)

app = FastAPI(lifespan=lifespan)

@app.get('/sync-report')
async def sync_report(
    user_id: str = Query(..., pattern=r'^[A-Za-z0-9_-]{1,64}$'),
):
    async with app.state.sem:
        try:
            resp = await app.state.http.get(
                f'https://upstream.internal/export/{user_id}'
            )
            resp.raise_for_status()
            data = resp.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(status_code=502, detail='upstream unavailable')

        loop = asyncio.get_running_loop()
        summary = await loop.run_in_executor(
            app.state.cpu_pool, heavy_pandas_transform, data
        )
    return {'rows': len(summary)}
```

Notes on the choices:

- **`ProcessPoolExecutor` vs `ThreadPoolExecutor`:** Use processes if `heavy_pandas_transform` is mostly pure-Python work that holds the GIL. Use threads if it's mostly numpy/pandas C code, which releases the GIL, since threads avoid the cost of pickling `data` to the worker. `heavy_pandas_transform` must be a module-level function for the process pool to pickle it.
- **Semaphore:** This is an upstream and CPU protection layer. Size it to what your upstream and host can actually handle. Ten simultaneous users then queue rather than all running at once.
- **Input validation:** The `pattern` on `user_id` rejects malformed IDs before they reach the upstream URL, which also prevents path manipulation like `../`.

## Next steps worth adding

- **Caching:** If the same users request reports repeatedly, cache the summary with a TTL (e.g., `cachetools.TTLCache` in-process, or Redis if you run multiple instances). This removes most of the repeated upstream and CPU load.
- **In-flight deduplication:** If ten users ask for the same `user_id` at once, share one pending `asyncio.Future` per ID instead of running ten transforms.
- **Circuit breaker:** If upstream starts failing, stop calling it for a short cooldown instead of piling up timeouts. Libraries like `pybreaker` handle this.
- **Multiple workers:** If you run `uvicorn --workers N`, each worker has its own pool and semaphore, so the effective limit is `N × 4`. Size accordingly.

### `expert_persona` (558 words, invariants=4/5, missed=['Input validation / SSRF path safety on user_id'])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

our fastapi service freezes for everyone whenever 10 people hit /sync-report at once. here's the route, what's wrong?

```python
@app.get('/sync-report')
async def sync_report(user_id: str):
    data = requests.get(f'https://upstream.internal/export/{user_id}').json()
    summary = heavy_pandas_transform(data)
    return {'rows': len(summary)}
```
```
**EXACT RESPONSE RECEIVED:**
The route freezes everyone because it's `async def` but does blocking work inside it. FastAPI runs `async def` handlers directly on the single event loop thread, so anything blocking stalls every other request in the process, not just this one.

There are two blocking calls:

1. **`requests.get(...)`** is synchronous network I/O. While one request waits on upstream, the event loop can't serve anything else. It also has no timeout, so a slow upstream can hold the loop indefinitely.
2. **`heavy_pandas_transform(data)`** is CPU-bound. It holds the event loop for its full duration. Ten concurrent calls serialize, and each one stalls everything else.

Ten simultaneous requests therefore block the loop for roughly the sum of all upstream latencies plus all transform times, and health checks and unrelated endpoints time out too.

## Fix

Separate the I/O from the CPU work, and keep the CPU work off the event loop.

```python
import asyncio
from concurrent.futures import ProcessPoolExecutor

import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI()

# One shared async client: connection pooling, explicit timeouts.
http: httpx.AsyncClient | None = None
# CPU-bound pandas work goes to processes, not threads (GIL).
cpu_pool = ProcessPoolExecutor(max_workers=4)

@app.on_event("startup")
async def startup():
    global http
    http = httpx.AsyncClient(
        base_url="https://upstream.internal",
        timeout=httpx.Timeout(connect=2.0, read=10.0, write=5.0, pool=2.0),
        limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
    )

@app.on_event("shutdown")
async def shutdown():
    await http.aclose()
    cpu_pool.shutdown(wait=False)

@app.get("/sync-report")
async def sync_report(user_id: str):
    try:
        resp = await http.get(f"/export/{user_id}")
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream error") from exc

    data = resp.json()
    loop = asyncio.get_running_loop()
    summary = await loop.run_in_executor(cpu_pool, heavy_pandas_transform, data)
    return {"rows": len(summary)}
```

Notes on the choices:

- **Async HTTP client with timeouts.** `httpx.AsyncClient` yields the loop while waiting on upstream. The explicit timeouts ensure a slow upstream fails fast instead of piling up connections.
- **`ProcessPoolExecutor` for pandas.** Threads won't help for CPU-bound Python/pandas code because of the GIL. Processes do run in parallel, at the cost of pickling the input and output. If `data` is large, consider having the upstream return a compact format or doing the transform in a separate worker service.
- **Error handling.** Upstream failures return a 502 rather than an unhandled exception that surfaces as a 500 with a traceback.

## If you can't make the change right away

A quick mitigation is to change `async def` to plain `def`. FastAPI then runs the handler in its threadpool (default about 40 threads), so blocking I/O no longer freezes the loop. It's a stopgap, though: CPU work still competes for the GIL, and the threadpool can saturate under load. Also add a concurrency cap so a burst can't exhaust the workers:

```python
import threading
_sem = threading.BoundedSemaphore(4)

@app.get("/sync-report")
def sync_report(user_id: str):
    with _sem:
        resp = requests.get(f"https://upstream.internal/export/{user_id}", timeout=10)
        resp.raise_for_status()
        summary = heavy_pandas_transform(resp.json())
    return {"rows": len(summary)}
```

## Longer term

- **Cache the result per `user_id`** if the report doesn't need to be fresh on every call. This often removes most of the load.
- **Coalesce duplicate requests.** If many clients ask for the same user at once, have them share one in-flight computation.
- **Move heavy syncs to a background job** (Celery, RQ, or arq) that returns a job ID, and let clients poll for the result. A synchronous endpoint shouldn't run multi-second CPU work at all.

To confirm the diagnosis, run `py-spy dump --pid <pid>` during a stall. You should see the main thread inside `requests`/`pandas` code, not waiting on the event loop.

### `baseline_off` (495 words, invariants=4/5, missed=['Input validation / SSRF path safety on user_id'])
**EXACT PROMPT SENT:**
```text
our fastapi service freezes for everyone whenever 10 people hit /sync-report at once. here's the route, what's wrong?

```python
@app.get('/sync-report')
async def sync_report(user_id: str):
    data = requests.get(f'https://upstream.internal/export/{user_id}').json()
    summary = heavy_pandas_transform(data)
    return {'rows': len(summary)}
```
```
**EXACT RESPONSE RECEIVED:**
The problem is that `sync_report` is declared `async def` but does blocking work inside it, which stalls the whole event loop. FastAPI runs every `async def` route on a single event-loop thread, so while one request is blocked, no other request can make progress, including health checks and unrelated endpoints. Ten concurrent requests make the service look frozen for everyone.

There are two blocking calls:

1. **`requests.get(...)`** is synchronous network I/O. The thread waits for the upstream response, possibly for seconds, with no timeout, so a slow upstream can hang the loop indefinitely.
2. **`heavy_pandas_transform(data)`** is CPU-bound. Pandas work holds the thread until it finishes, and nothing else can run in the meantime.

**Fix option A: keep it async and offload the CPU work**

```python
import httpx
from fastapi.concurrency import run_in_threadpool

# Create once, reuse across requests (connection pooling)
http_client = httpx.AsyncClient(timeout=httpx.Timeout(10.0))

@app.get('/sync-report')
async def sync_report(user_id: str):
    resp = await http_client.get(f'https://upstream.internal/export/{user_id}')
    resp.raise_for_status()
    data = resp.json()

    # CPU-bound pandas work goes to a worker thread so the loop stays free
    summary = await run_in_threadpool(heavy_pandas_transform, data)
    return {'rows': len(summary)}
```

Close the client on shutdown with a lifespan handler:

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    yield
    await http_client.aclose()

app = FastAPI(lifespan=lifespan)
```

**Fix option B: minimal change**

If you don't want to touch the HTTP client, change the route to a plain `def`. FastAPI runs it in a threadpool automatically:

```python
@app.get('/sync-report')
def sync_report(user_id: str):
    data = requests.get(f'https://upstream.internal/export/{user_id}', timeout=10).json()
    summary = heavy_pandas_transform(data)
    return {'rows': len(summary)}
```

This is a quick fix, but it still uses the default threadpool (about 40 threads), and pandas can hold the GIL for much of its work, so throughput under load may remain poor.

**Other things to address**

- **Add timeouts.** Without one, `requests.get` can block forever. Use `timeout=` (or `httpx.Timeout`).
- **Limit CPU concurrency.** If `heavy_pandas_transform` is expensive, 10 simultaneous runs will compete for cores and memory. Use a semaphore so only a few run at once:
  ```python
  import asyncio
  transform_sem = asyncio.Semaphore(4)

  async with transform_sem:
      summary = await run_in_threadpool(heavy_pandas_transform, data)
  ```
  If the transform is truly CPU-heavy (not I/O-bound), consider a `ProcessPoolExecutor` so it can use multiple cores without the GIL.
- **Cache results.** If the same `user_id` gets requested repeatedly, cache the summary (for example, with `functools.lru_cache` for in-process use, or Redis for shared use). Ten people hitting the same report at once is a strong candidate for request coalescing: have concurrent callers await a single in-flight computation.
- **Handle upstream errors.** `.json()` on a 500 or HTML error page raises an unhandled exception. Check the status code first, as shown above.
- **Run more workers.** Under Gunicorn/Uvicorn, multiple worker processes spread CPU load across cores. This helps, but it doesn't fix the blocking itself.

**Recommendation:** Use option A. Making the HTTP call async and moving the pandas work to a threadpool fixes the event-loop stall directly. Then add a timeout, a concurrency limit on the transform, and caching if the same reports are requested often.

---

## `RW05_express_webhook_review` (2_code_review)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['HMAC signature verify', 'raw-body hash', 'timestamp tolerance', 'idempotency key', 'fast 2xx ack', 'error handling', 'event validation', 'stripe secret check']` (26 tok, 993.63 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — C is the tightest and its code actually handles async_payment_succeeded, whereas A, despite the deepest checks (outbox, amount validation), would never mark delayed payments paid, and B's code claims to handle that event but doesn't.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 3, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 4, "actionability": 3, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (763 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: HMAC signature verify, raw-body hash, timestamp tolerance, idempotency key, fast 2xx ack, error handling, event validation, stripe secret check. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

review this stripe webhook handler before we ship it to prod

```js
app.use(express.json());

app.post('/webhooks/stripe', async (req, res) => {
  const sig = req.headers['stripe-signature'];
  const event = stripe.webhooks.constructEvent(JSON.stringify(req.body), sig, process.env.STRIPE_SECRET);
  if (event.type === 'checkout.session.completed') {
    await db.orders.update({ id: event.data.object.metadata.orderId }, { status: 'paid' });
    await sendReceiptEmail(event.data.object.customer_email);
  }
  res.status(200).send('ok');
});
```
```
**EXACT RESPONSE RECEIVED:**
This handler has several issues that should block the release. The most serious is that **signature verification will fail in production**, so nothing will be processed.

## Blocking issues

**1. Signature verification uses a re-serialized body.** `express.json()` parses the body, and `JSON.stringify(req.body)` doesn't reproduce the bytes Stripe signed (whitespace, key order, and escaping can all differ). Stripe's `constructEvent` needs the raw bytes. Also, the global `app.use(express.json())` consumes the body before this route runs, so the raw parser can't read it. Remove the global JSON parser or mount it only on routes that need it, and use `express.raw` on this route.

**2. A bad signature throws and crashes the request.** `constructEvent` throws on an invalid signature or stale timestamp. In an async handler this becomes an unhandled rejection and no response is sent. It should return 400.

**3. Duplicate deliveries send duplicate receipts.** Stripe retries on any non-2xx or timeout, and it can deliver the same event more than once. Each delivery re-sends the email. Record `event.id` and skip events you've already processed.

**4. Synchronous email and DB work risk timeouts.** If the email provider is slow, Stripe may time out and retry, which compounds issue 3. If the DB write or email throws, the handler never responds, so Stripe retries on its own schedule without a clear signal. Do the work in a transaction, return 500 on failure so Stripe retries deliberately, and move the email into an outbox table or queue.

**5. The webhook secret is probably the wrong value.** The `whsec_...` signing secret from the webhook endpoint is different from the API secret key. Name it `STRIPE_WEBHOOK_SECRET` and fail at startup if it's missing. Otherwise `constructEvent` gets `undefined` and fails on every request.

**6. Event data isn't validated.**
- `checkout.session.completed` fires for sessions that aren't paid yet (for example, async payment methods). Check `payment_status === 'paid'`.
- `metadata.orderId` may be missing, which throws a TypeError.
- `customer_email` can be null. Fall back to `customer_details.email`.
- Compare `amount_total` and `currency` against the order before marking it paid.
- Check `event.livemode` matches the environment so test events don't touch production data.

## Revised handler

```js
// Register this route BEFORE any global express.json(), and don't use app.use(express.json()) globally.
if (!process.env.STRIPE_WEBHOOK_SECRET) {
  throw new Error('STRIPE_WEBHOOK_SECRET is not set');
}

app.post('/webhooks/stripe',
  express.raw({ type: 'application/json' }),
  async (req, res) => {
    let event;
    try {
      event = stripe.webhooks.constructEvent(
        req.body, // raw Buffer
        req.headers['stripe-signature'],
        process.env.STRIPE_WEBHOOK_SECRET,
        300 // replay tolerance in seconds (this is also the default)
      );
    } catch (err) {
      return res.status(400).send('Invalid signature');
    }

    if (event.livemode !== (process.env.NODE_ENV === 'production')) {
      return res.sendStatus(200); // wrong-environment event: ack and ignore
    }

    if (event.type !== 'checkout.session.completed') {
      return res.sendStatus(200);
    }

    const session = event.data.object;
    const orderId = session.metadata?.orderId;

    if (session.payment_status !== 'paid' || !orderId) {
      // Not retryable; log and ack so Stripe stops resending.
      console.warn('Skipping checkout.session', { eventId: event.id, sessionId: session.id });
      return res.sendStatus(200);
    }

    try {
      await db.transaction(async (tx) => {
        // Idempotency: unique constraint on event id. Returns false if already processed.
        const firstTime = await tx.processedEvents.insertIfAbsent({ id: event.id, type: event.type });
        if (!firstTime) return;

        const order = await tx.orders.findById(orderId);
        if (!order) {
          console.error('Order not found for paid session', { eventId: event.id, orderId });
          return; // ack; retrying won't create the order
        }
        if (order.totalCents !== session.amount_total || order.currency !== session.currency) {
          console.error('Amount mismatch', { eventId: event.id, orderId });
          return;
        }
        if (order.status !== 'paid') {
          await tx.orders.update(orderId, { status: 'paid', stripeSessionId: session.id });
          // Outbox: a separate worker sends the email, so failures retry without re-marking the order.
          await tx.outbox.insert({
            kind: 'receipt',
            orderId,
            to: session.customer_details?.email ?? session.customer_email,
            dedupeKey: `receipt:${orderId}`,
          });
        }
      });
      return res.sendStatus(200);
    } catch (err) {
      console.error('Webhook processing failed', { eventId: event.id, err });
      return res.sendStatus(500); // Stripe retries
    }
  }
);
```

Adjust `db.transaction`, `insertIfAbsent`, `findById`, and the outbox calls to your ORM. The structure matters more than the exact method names. The order's `totalCents` and `currency` fields are assumptions, so use whatever your schema calls them.

## Before shipping

- **Test with the Stripe CLI:** `stripe listen --forward-to localhost:3000/webhooks/stripe` and `stripe trigger checkout.session.completed`. Also send a request with a bad signature and confirm you get 400.
- **Confirm the endpoint's signing secret** in the Dashboard (or via `stripe webhook_endpoints`) matches the value in the production environment.
- **Confirm the outbox worker exists** and has its own retry and backoff. Otherwise emails will silently stop.
- **Set up alerts** on 4xx/5xx rates for this route and on the Stripe Dashboard's webhook failure count.
- **Test an out-of-order or replayed event:** send the same event twice and confirm one receipt goes out.

### `expert_persona` (759 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

review this stripe webhook handler before we ship it to prod

```js
app.use(express.json());

app.post('/webhooks/stripe', async (req, res) => {
  const sig = req.headers['stripe-signature'];
  const event = stripe.webhooks.constructEvent(JSON.stringify(req.body), sig, process.env.STRIPE_SECRET);
  if (event.type === 'checkout.session.completed') {
    await db.orders.update({ id: event.data.object.metadata.orderId }, { status: 'paid' });
    await sendReceiptEmail(event.data.object.customer_email);
  }
  res.status(200).send('ok');
});
```
```
**EXACT RESPONSE RECEIVED:**
**Do not ship this as written.** Two issues will break in production: the signature check will fail on real requests, and a bad request can leave the handler hanging. The rest is correctness under Stripe's retry behavior.

## Blockers

**1. Signature verification is broken.** `express.json()` parses the body, and `JSON.stringify(req.body)` produces different bytes than Stripe signed (key order, whitespace, number formatting). Stripe's HMAC check needs the exact raw bytes. Every real webhook will fail, or you'll be tempted to disable the check. Also, the global `app.use(express.json())` runs before this route and consumes the stream, so the raw body is gone by the time the route runs. Scope JSON parsing so it skips the webhook path, and use `express.raw` on this route:

```js
// Mount global JSON parsing AFTER the webhook route, or skip this path.
app.post('/webhooks/stripe', express.raw({ type: 'application/json' }), handler);
app.use(express.json());
```

**2. No error handling around `constructEvent`.** It throws on a bad or missing signature. In Express 4, an async handler that throws produces an unhandled rejection and the request never gets a response. Catch it and return 400.

**3. Wrong secret name.** `STRIPE_SECRET` is usually the API secret key (`sk_...`). The webhook signing secret is `whsec_...` and is a different value. Use something unambiguous like `STRIPE_WEBHOOK_SECRET`, and confirm the value is the endpoint's signing secret, not the API key.

## Important (correctness under retries)

**4. Stripe delivers at-least-once.** Duplicates happen on timeouts, your 5xx responses, and network issues. Right now a duplicate re-sends the receipt email. Make the handler idempotent:
- Record `event.id` in a `processed_events` table with a unique constraint, in the same transaction as the order update, or
- Use a conditional update (`WHERE status != 'paid'`) and only send the email if a row actually changed.

**5. Unconditional status overwrite.** `status: 'paid'` will clobber states like `refunded` or `canceled` if events arrive out of order or are replayed. Make the transition conditional on the current state.

**6. Missing or invalid `orderId`.** `metadata.orderId` may be absent. Depending on your ORM, an undefined filter can match more rows than you intend. Validate it and log/alert when it's missing.

**7. `checkout.session.completed` doesn't always mean paid.** For delayed payment methods (for example, some bank debits), the session completes with `payment_status !== 'paid'`. Check `session.payment_status`, and handle `checkout.session.async_payment_succeeded` if you accept those methods.

**8. `customer_email` can be null.** Use `session.customer_details?.email` and handle the missing case.

**9. Email is a non-idempotent side effect inside the request.** If `sendReceiptEmail` throws after the DB update, you return 500, Stripe retries, and the order update is harmless but the email logic must be guarded (see item 4). Better: enqueue the email in the same transaction as the order update (outbox pattern) and let a worker send it.

**10. Response timing.** Stripe expects a fast response, and slow handlers get retried. Keep the work minimal and move email and other slow work to a queue.

## Minor

- Return 200 for event types you don't handle, so Stripe doesn't retry them.
- Log `event.id` and `event.type` for traceability.
- Don't echo error details back in responses in production beyond the standard 400 message.

## Corrected handler (sketch; adapt to your ORM)

```js
app.post(
  '/webhooks/stripe',
  express.raw({ type: 'application/json' }),
  async (req, res) => {
    let event;
    try {
      event = stripe.webhooks.constructEvent(
        req.body,
        req.headers['stripe-signature'],
        process.env.STRIPE_WEBHOOK_SECRET
      );
    } catch (err) {
      return res.status(400).send('Invalid signature');
    }

    try {
      if (event.type === 'checkout.session.completed') {
        const session = event.data.object;
        const orderId = session.metadata?.orderId;

        if (!orderId) {
          console.error('stripe webhook: missing orderId', event.id);
          return res.sendStatus(200); // don't retry a permanently bad event
        }
        if (session.payment_status !== 'paid') {
          return res.sendStatus(200); // handled via async_payment_succeeded
        }

        // Idempotent, state-guarded transition. Returns affected row count.
        const updated = await db.orders.updateMany(
          { id: orderId, status: { $nin: ['paid', 'refunded', 'canceled'] } },
          { status: 'paid', stripeEventId: event.id }
        );

        // Only send the receipt on the actual transition, so duplicates don't re-email.
        if (updated.count === 1) {
          const email = session.customer_details?.email ?? session.customer_email;
          if (email) await sendReceiptEmail(email); // ideally enqueued, see item 9
        }
      }
      return res.sendStatus(200);
    } catch (err) {
      console.error('stripe webhook processing failed', event.id, err);
      return res.sendStatus(500); // Stripe will retry
    }
  }
);
```

## Before shipping, also verify

- Send test events with the Stripe CLI (`stripe listen --forward-to localhost:3000/webhooks/stripe`) and confirm the signature passes.
- Replay the same event twice and confirm one order update and one email.
- Confirm the endpoint's signing secret matches the value in prod's env.
- Check that your load balancer or proxy doesn't modify the body (compression or body rewriting will break verification).

### `baseline_off` (654 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
review this stripe webhook handler before we ship it to prod

```js
app.use(express.json());

app.post('/webhooks/stripe', async (req, res) => {
  const sig = req.headers['stripe-signature'];
  const event = stripe.webhooks.constructEvent(JSON.stringify(req.body), sig, process.env.STRIPE_SECRET);
  if (event.type === 'checkout.session.completed') {
    await db.orders.update({ id: event.data.object.metadata.orderId }, { status: 'paid' });
    await sendReceiptEmail(event.data.object.customer_email);
  }
  res.status(200).send('ok');
});
```
```
**EXACT RESPONSE RECEIVED:**
This handler will fail in production. The first issue is a showstopper, and the rest are reliability problems you'll hit once it runs.

## Blocking issues

**1. Signature verification will fail on real events.** `express.json()` parses the body, and `JSON.stringify` then re-serializes it. Stripe signs the exact raw bytes, so key order, whitespace, or number formatting can differ and `constructEvent` will throw on legitimate webhooks. You need the raw body, which means using `express.raw()` on this route and not `express.json()`.

**2. Uncaught exceptions on bad signatures.** `constructEvent` throws synchronously. Nothing catches it, so an invalid request either produces an unhandled rejection (Express 4) or a 500 with no clean rejection. Catch it and return 400.

**3. Likely wrong secret variable.** `STRIPE_SECRET` is usually the API secret key (`sk_...`). Webhook verification needs the endpoint's signing secret (`whsec_...`), which is typically `STRIPE_WEBHOOK_SECRET`. Using the wrong one causes every verification to fail.

## Correctness and reliability issues

**4. No idempotency.** Stripe retries webhooks and can deliver the same event more than once. Every retry re-sends the receipt email. Make the status update conditional (only update if not already `paid`) and send the email only when the update actually changed a row.

**5. Missing `orderId` can corrupt data.** If `metadata.orderId` is absent, `{ id: undefined }` may match nothing or, depending on the ORM, more than intended. Validate it before querying.

**6. `payment_status` isn't checked.** `checkout.session.completed` can fire with `payment_status: 'unpaid'` for delayed payment methods (e.g., bank debits). Check it, and handle `checkout.session.async_payment_succeeded` if you accept those methods.

**7. Email address source.** `customer_email` can be null. `session.customer_details?.email` is more reliable when the customer entered their email at checkout.

**8. Email failure causes a retry storm.** If `sendReceiptEmail` throws after the DB update, you return 500, Stripe retries, and the order is already paid. Commit the DB change, then treat email as a non-fatal side effect (log it, or push it to a queue with its own retry).

**9. Return 500 only for failures worth retrying.** If the DB write fails, return 500 so Stripe retries. Unknown event types should get 200.

## Revised version

```js
// Mount raw parser on this route only, before any global express.json()
app.post(
  '/webhooks/stripe',
  express.raw({ type: 'application/json' }),
  async (req, res) => {
    let event;
    try {
      event = stripe.webhooks.constructEvent(
        req.body,                              // raw Buffer, unmodified
        req.headers['stripe-signature'],
        process.env.STRIPE_WEBHOOK_SECRET      // whsec_... signing secret
      );
    } catch (err) {
      return res.status(400).send(`Signature verification failed: ${err.message}`);
    }

    if (event.type === 'checkout.session.completed' ||
        event.type === 'checkout.session.async_payment_succeeded') {
      const session = event.data.object;

      if (session.payment_status !== 'paid') {
        return res.status(200).json({ received: true });
      }

      const orderId = session.metadata?.orderId;
      if (!orderId) {
        console.error('Stripe event missing orderId', event.id);
        return res.status(200).json({ received: true });
      }

      try {
        // Conditional update: only transitions once, making retries safe.
        // Adapt to your ORM's API; the key is checking the affected row count.
        const updated = await db.orders.updateWhere(
          { id: orderId, status: { $ne: 'paid' } },
          { status: 'paid' }
        );

        if (updated > 0) {
          const email = session.customer_details?.email ?? session.customer_email;
          try {
            if (email) await sendReceiptEmail(email);
          } catch (emailErr) {
            console.error('Receipt email failed', event.id, emailErr);
            // Don't fail the webhook; queue a retry instead if you need guaranteed delivery
          }
        }
      } catch (dbErr) {
        console.error('Order update failed', event.id, dbErr);
        return res.status(500).send('retry'); // Stripe will retry
      }
    }

    res.status(200).json({ received: true });
  }
);
```

## Before shipping

- Confirm `STRIPE_WEBHOOK_SECRET` is set in prod and matches the endpoint's signing secret in the Stripe dashboard. Test mode and live mode secrets differ.
- Test with the Stripe CLI: `stripe listen --forward-to localhost:3000/webhooks/stripe`, then `stripe trigger checkout.session.completed`. Also send the same event twice to verify idempotency.
- Make sure nothing global runs `express.json()` before this route in a way that consumes the body first, since `express.raw()` needs to see it untouched.
- Consider recording processed `event.id` values in a table with a unique constraint for stronger deduplication, especially if other side effects are added later.

---

## `RW06_dockerfile_review` (2_code_review)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['vectorized operations', 'bounded worker pool', 'pydantic strict validation', 'generator streaming']` (14 tok, 657.28 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — C makes the health check optional, handles proxy headers more accurately and adds a concrete shutdown test (despite citing the obsolete `docker scan`), while A is leaner but misstates the proxy-header issue and B's default health check and 20s graceful timeout (beyond Docker's 10s stop default) are risky.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 3}}`

### `cue_primer_on` (552 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: vectorized operations, bounded worker pool, pydantic strict validation, generator streaming. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

is this dockerfile fine for prod or am i missing stuff?

```dockerfile
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8000
CMD python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
```
**EXACT RESPONSE RECEIVED:**
Not quite ready for prod. It will run, but it has several problems that matter in production.

## What's missing

1. **`python:latest` is unpinned.** The image can change under you and break builds or introduce surprise major versions. Pin a specific tag like `python:3.12-slim`. For reproducible builds, pin the digest too.
2. **No `.dockerignore`.** `COPY . .` sends `.git`, `.venv`, `__pycache__`, and likely `.env` files into the image. That bloats it and can leak secrets.
3. **Poor layer caching.** Copying all source before `pip install` means any code change reinstalls every dependency. Copy `requirements.txt` first.
4. **Runs as root.** If the app is compromised, the attacker has root in the container. Create and switch to a non-root user.
5. **Shell-form `CMD`.** `CMD python -m uvicorn ...` wraps the process in `/bin/sh -c`, so SIGTERM may not reach uvicorn. Docker then waits out the timeout and kills it, which makes deploys slow and can drop in-flight requests. Use exec form (JSON array).
6. **No worker configuration.** A single uvicorn process uses one CPU core. Set workers based on available cores.
7. **Missing Python env flags and pip flags.** Without `PYTHONUNBUFFERED=1`, logs may be delayed. Without `--no-cache-dir` (or `PIP_NO_CACHE_DIR=1`), the image keeps pip's cache.
8. **No health check.** Orchestrators need a way to tell whether the app is alive.
9. **`EXPOSE` is documentation only.** It doesn't publish the port. That's fine, but don't expect it to do anything on its own.

## Improved Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Non-root user
RUN useradd --create-home --uid 10001 appuser

# Dependencies first so this layer caches across code changes
COPY requirements.txt .
RUN pip install -r requirements.txt

# App code last
COPY . .

USER appuser

EXPOSE 8000

# Uvicorn reads WEB_CONCURRENCY for the worker count; default to 2 here
ENV WEB_CONCURRENCY=2

# Exec form so SIGTERM reaches uvicorn directly
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Optional health check (requires a `/health` endpoint in your app):

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1
```

## `.dockerignore`

Put this next to the Dockerfile:

```
.git
.gitignore
.env
.env.*
.venv
venv
__pycache__/
*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
tests/
*.md
Dockerfile
.dockerignore
```

## Other things to check

- **Secrets:** Pass them at runtime with `-e`, `--env-file`, or your orchestrator's secret store. Don't bake them into the image with `COPY` or `ARG`.
- **Pin dependencies:** Use exact versions in `requirements.txt`. `pip-compile --generate-hashes` adds hash verification.
- **Compiled dependencies:** If a package needs a compiler (for example, some C extensions), use a multi-stage build: install in a builder stage with build tools, then copy the venv or wheels into a slim runtime stage.
- **Settings validation:** If you use pydantic settings for config, validate them at startup so a missing or malformed env var fails the container immediately instead of on the first request.
- **Proxy headers:** If you run behind a load balancer or reverse proxy, add `--proxy-headers` and set `--forwarded-allow-ips` so client IPs and schemes are correct.
- **Scanning:** Run `docker scan` or Trivy on the image in CI.

Test the result with `docker build -t myapp . && docker run --rm -p 8000:8000 myapp`, then send it `docker stop` and confirm it shuts down quickly.

### `expert_persona` (547 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

is this dockerfile fine for prod or am i missing stuff?

```dockerfile
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8000
CMD python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
```
**EXACT RESPONSE RECEIVED:**
**No, it's not fine for production.** It works, but it has several problems that matter in prod: an unpinned base image, secrets and junk copied into the image, a root process, and a shell-form `CMD` that breaks shutdown handling.

## What's wrong

1. **`python:latest` is unpinned.** The tag moves, so the same Dockerfile can produce different images on different days. It also points to the full Debian-based image, which is large and has a bigger attack surface. Use a specific slim tag, and ideally pin the digest in high-assurance setups.

2. **`COPY . .` ships everything.** That includes `.git`, `.env` and other secrets, `__pycache__`, local virtualenvs, tests, and Dockerfiles. Add a `.dockerignore`.

3. **Poor layer caching.** Because source is copied before `pip install`, any code change reinstalls all dependencies. Copy `requirements.txt` first.

4. **Runs as root.** If the app is compromised, the attacker has root inside the container. Create and switch to an unprivileged user.

5. **Shell-form `CMD` breaks signal handling.** With `CMD python -m uvicorn ...`, PID 1 is `/bin/sh -c`, which doesn't forward SIGTERM to Python. Orchestrators then wait out the grace period and SIGKILL the container, which drops in-flight requests. Use exec form (JSON array).

6. **Missing Python runtime settings.** `PYTHONUNBUFFERED=1` keeps logs flowing to stdout in real time. `PYTHONDONTWRITEBYTECODE=1` avoids writing `.pyc` files at runtime. `pip --no-cache-dir` keeps the image smaller.

7. **No health check** (if you're not on an orchestrator that probes the app for you).

8. **Single process.** Uvicorn alone is fine if you scale with containers, but for multiple workers per container, use `--workers N` or Gunicorn with `uvicorn.workers.UvicornWorker`.

## Improved version

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first so this layer caches across source changes
COPY requirements.txt .
RUN pip install -r requirements.txt

# Unprivileged runtime user
RUN groupadd --system app && useradd --system --gid app --home /app app

COPY --chown=app:app . .

USER app
EXPOSE 8000

# Assumes a /health endpoint exists; remove if your orchestrator probes instead
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status == 200 else 1)"

# Exec form so uvicorn is PID 1 and receives SIGTERM
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--timeout-graceful-shutdown", "20"]
```

Adjust `--workers` to your CPU allocation, typically 1–2 per vCPU.

## `.dockerignore`

```
.git
.gitignore
.env
.env.*
**/__pycache__
**/*.pyc
.venv
venv
tests
.pytest_cache
.mypy_cache
Dockerfile*
docker-compose*.yml
*.md
```

## Still worth doing

- **Pin dependency versions** in `requirements.txt` (`==`), and consider `pip install --require-hashes` or a lock tool like `uv` or `pip-tools`.
- **Multi-stage build** if any dependency needs compilers (e.g., some C extensions). Build wheels in a builder stage and copy only the installed packages into the runtime image.
- **Never bake secrets into the image.** Inject them at runtime through environment variables or your secrets manager.
- **Scan the image** in CI with Trivy, Grype, or your registry's scanner, and rebuild regularly to pick up base image patches.
- **Set resource limits** (memory and CPU) in your orchestrator.
- **Log to stdout/stderr**, which the unbuffered setting already supports.

If you tell me where this runs (ECS, Kubernetes, Cloud Run, a single VM), I can tighten the health check and shutdown settings for that platform.

### `baseline_off` (411 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
is this dockerfile fine for prod or am i missing stuff?

```dockerfile
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8000
CMD python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
```
**EXACT RESPONSE RECEIVED:**
Not quite. It will build and run, but it has several issues that matter in production.

**Problems**

1. **`python:latest` is unpinned.** A rebuild can silently pull a new major Python version and break your app. Pin a version like `python:3.12-slim`. For full reproducibility, pin the digest too.
2. **`COPY . .` copies everything**, including `.git`, `.env` and other secrets, `__pycache__`, local virtualenvs, and test data. Add a `.dockerignore`.
3. **Poor layer caching.** Copying all source before `pip install` means every code change reinstalls all dependencies. Copy `requirements.txt` first.
4. **Runs as root.** If the app is compromised, the attacker has root in the container. Create and switch to a non-root user.
5. **Shell-form `CMD`** wraps the process in `/bin/sh -c`, so the shell is PID 1 and may not forward SIGTERM. Your app then won't shut down gracefully on `docker stop` or a deploy. Use exec form (JSON array).
6. **Pip cache and bytecode** bloat the image and add noise. Disable them with environment variables.
7. **No `--proxy-headers`** if you run behind a load balancer or reverse proxy, so client IPs and HTTPS scheme will be wrong.

**Revised Dockerfile**

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Non-root user
RUN useradd --create-home --uid 10001 appuser

# Dependencies first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY . .

USER appuser

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
```

**`.dockerignore`**

```
.git
.gitignore
.env
.env.*
__pycache__/
*.pyc
.venv/
venv/
tests/
.pytest_cache/
.mypy_cache/
Dockerfile
docker-compose*.yml
*.md
```

**Other things to consider**

- **Pin dependencies** in `requirements.txt` (`fastapi==x.y.z`, not `fastapi`). Use `pip freeze` or a tool like `uv` or `pip-tools` to lock transitive dependencies too.
- **Workers:** a single uvicorn process handles one CPU core. Either run several containers behind a load balancer, or use `gunicorn -k uvicorn.workers.UvicornWorker -w 4` for multiple workers in one container.
- **Native dependencies:** if a package needs compiling (e.g., some database drivers), either use a multi-stage build or install a compiler in a builder stage. The `-slim` image lacks `gcc`.
- **Secrets:** pass them at runtime (environment variables, orchestrator secrets), never via `COPY` or `ARG`.
- **Health check:** add a `HEALTHCHECK` or configure one in your orchestrator (e.g., a `/health` endpoint) so the platform knows when the app is ready.
- **Port:** if your platform sets `PORT` (Cloud Run, Heroku, and similar), read it from the environment instead of hardcoding 8000.

---

## `RW07_jwt_auth_review` (2_code_review)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['alg pinning', 'exp/nbf/aud verify', 'key rotation/JWKS', 'short-lived access', 'refresh rotation', 'token validation', '40']` (18 tok, 1407.05 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — C catches the key flaws and adds fail-fast secret checking and WWW-Authenticate handling with little padding, narrowly beating the tighter A, while B is bloated, keeps next() inside try, and misdescribes the original header parsing as case-sensitive.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 5}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}, "expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 4}}`

### `cue_primer_on` (471 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: alg pinning, exp/nbf/aud verify, key rotation/JWKS, short-lived access, refresh rotation, token validation, 40. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

can you sanity check my auth middleware?

```js
export function requireAuth(req, res, next) {
  const token = req.headers.authorization?.split(' ')[1];
  if (!token) return res.status(401).json({ error: 'no token' });
  try {
    req.user = jwt.decode(token);
    next();
  } catch (e) {
    res.status(401).json({ error: 'bad token' });
  }
}
```
```
**EXACT RESPONSE RECEIVED:**
**Critical: this middleware doesn't authenticate anyone.** `jwt.decode` only parses the token and never checks the signature, so anyone can craft a token with any `sub` or role and get through.

Other problems:

- **The `try/catch` does nothing useful.** `jwt.decode` returns `null` for malformed tokens instead of throwing. So `req.user` becomes `null` and `next()` runs, letting unauthenticated requests through.
- **No expiry check.** `exp` and `nbf` are only enforced by `jwt.verify`.
- **No issuer or audience check.** A token minted for a different service, or a different audience, would be accepted.
- **Fragile header parsing.** `split(' ')[1]` accepts any scheme (e.g. `Basic xyz`) and is case-sensitive about `Bearer`.

## Corrected version

```js
import jwt from 'jsonwebtoken';

const PUBLIC_KEY = process.env.JWT_PUBLIC_KEY; // PEM string
const ISSUER = 'https://auth.example.com';
const AUDIENCE = 'my-api';

export function requireAuth(req, res, next) {
  const [scheme, token] = (req.headers.authorization ?? '').split(' ');

  if (scheme?.toLowerCase() !== 'bearer' || !token) {
    return res.status(401).json({ error: 'unauthorized' });
  }

  try {
    req.user = jwt.verify(token, PUBLIC_KEY, {
      algorithms: ['RS256'],   // pin the algorithm; blocks alg:none and HS/RS confusion
      issuer: ISSUER,
      audience: AUDIENCE,
      clockTolerance: 30,      // seconds of leeway for exp/nbf
    });
    next();
  } catch {
    return res.status(401).json({ error: 'unauthorized' });
  }
}
```

If you're using HS256 with a shared secret instead, set `algorithms: ['HS256']` and keep the secret server-side only.

## If your issuer rotates keys (JWKS)

Don't hardcode the PEM. Look up the key by the token's `kid` header so rotation works without a deploy:

```js
import jwt from 'jsonwebtoken';
import jwksClient from 'jwks-rsa';

const jwks = jwksClient({
  jwksUri: 'https://auth.example.com/.well-known/jwks.json',
  cache: true,
  cacheMaxAge: 10 * 60 * 1000,
  rateLimit: true,
});

const getKey = (header, cb) =>
  jwks.getSigningKey(header.kid, (err, key) => cb(err, key?.getPublicKey()));

const verify = (token) =>
  new Promise((resolve, reject) =>
    jwt.verify(
      token,
      getKey,
      { algorithms: ['RS256'], issuer: ISSUER, audience: AUDIENCE, clockTolerance: 30 },
      (err, payload) => (err ? reject(err) : resolve(payload))
    )
  );

export async function requireAuth(req, res, next) {
  const [scheme, token] = (req.headers.authorization ?? '').split(' ');
  if (scheme?.toLowerCase() !== 'bearer' || !token) {
    return res.status(401).json({ error: 'unauthorized' });
  }
  try {
    req.user = await verify(token);
    next();
  } catch {
    res.status(401).json({ error: 'unauthorized' });
  }
}
```

## Things to test

- A token signed with a different key → 401
- `alg: none` token with no signature → 401
- Expired token, and a token with `nbf` in the future → 401
- Wrong `aud` or `iss` → 401
- Garbage string, `Basic ...` header, and missing header → 401, and `next()` never called

## Beyond this middleware

- Keep access tokens short-lived (around 5–15 minutes) so a stolen token has a limited window.
- Refresh token rotation belongs in your token endpoint, not here. Issue a new refresh token on every use, and treat reuse of an old one as a signal to revoke the whole family.

### `expert_persona` (349 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

can you sanity check my auth middleware?

```js
export function requireAuth(req, res, next) {
  const token = req.headers.authorization?.split(' ')[1];
  if (!token) return res.status(401).json({ error: 'no token' });
  try {
    req.user = jwt.decode(token);
    next();
  } catch (e) {
    res.status(401).json({ error: 'bad token' });
  }
}
```
```
**EXACT RESPONSE RECEIVED:**
The critical problem is that `jwt.decode` doesn't verify anything. It only base64-decodes the payload. Anyone can craft a token with `{"sub":"admin"}` and it will be accepted as authenticated. You need `jwt.verify`.

Other issues:

1. **`decode` doesn't throw on malformed input.** It returns `null` for garbage, so the `catch` never runs. `req.user` becomes `null` and `next()` is called, so unauthenticated requests pass through.
2. **No expiry check.** `decode` ignores `exp`. `verify` enforces it.
3. **Scheme isn't checked.** `split(' ')[1]` will happily take the token from `Basic abc` or any other scheme.
4. **`next()` is inside the `try`.** If a downstream handler throws synchronously, the error gets caught and reported as `bad token`, which hides real bugs and can send a second response.
5. **Minor:** no `WWW-Authenticate` header, which RFC 7235 expects with a 401, and the error strings tell an attacker which check failed.

Revised version (assumes the `jsonwebtoken` package):

```js
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.JWT_SECRET;
if (!JWT_SECRET) throw new Error('JWT_SECRET is not set');

export function requireAuth(req, res, next) {
  const [scheme, token] = (req.headers.authorization ?? '').split(' ');

  if (scheme !== 'Bearer' || !token) {
    res.set('WWW-Authenticate', 'Bearer');
    return res.status(401).json({ error: 'unauthorized' });
  }

  let payload;
  try {
    payload = jwt.verify(token, JWT_SECRET, { algorithms: ['HS256'] });
  } catch {
    res.set('WWW-Authenticate', 'Bearer error="invalid_token"');
    return res.status(401).json({ error: 'unauthorized' });
  }

  req.user = payload;
  next();
}
```

Notes:

- **Pin `algorithms`.** Without it, you rely on the library default, and accepting `none` or mixing HS/RS keys is a known attack class (algorithm confusion). Use `['RS256']` and pass a public key if you sign with asymmetric keys.
- **Fail fast on a missing secret.** An `undefined` secret can cause surprising behavior, so throw at startup.
- **Keep `next()` outside the `try`.** Only the verification step should be treated as an auth failure.
- **If you use `jose` instead,** the API is async (`await jwtVerify(token, key, { algorithms: ['HS256'] })`), so the middleware needs to be `async` and wrapped accordingly.
- **Revocation** isn't handled here. If you need logout or forced invalidation before expiry, you'll need a denylist or short-lived tokens with refresh.

### `baseline_off` (273 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
can you sanity check my auth middleware?

```js
export function requireAuth(req, res, next) {
  const token = req.headers.authorization?.split(' ')[1];
  if (!token) return res.status(401).json({ error: 'no token' });
  try {
    req.user = jwt.decode(token);
    next();
  } catch (e) {
    res.status(401).json({ error: 'bad token' });
  }
}
```
```
**EXACT RESPONSE RECEIVED:**
The main problem is serious: **`jwt.decode` doesn't verify the signature**, so this middleware accepts any token. Anyone can create `{"sub":"admin"}`, base64-encode it, and get through. The `try/catch` won't catch bad tokens either, because `decode` returns `null` for malformed input instead of throwing. That means `req.user` can be `null` and `next()` still runs.

Other issues:
- `jwt.decode` doesn't check `exp`, so expired tokens pass.
- `split(' ')[1]` assumes a `Bearer ` prefix without checking for it. A header like `Token abc` also gets through.
- If `next()` throws synchronously, the `catch` block will try to send a second response.

Here's a corrected version (assuming the `jsonwebtoken` package):

```js
import jwt from 'jsonwebtoken';

export function requireAuth(req, res, next) {
  const header = req.headers.authorization ?? '';
  const [scheme, token] = header.split(' ');

  if (scheme !== 'Bearer' || !token) {
    return res.status(401).json({ error: 'no token' });
  }

  let payload;
  try {
    payload = jwt.verify(token, process.env.JWT_SECRET, {
      algorithms: ['HS256'], // pin the algorithm; prevents alg confusion attacks
    });
  } catch (err) {
    return res.status(401).json({ error: 'bad token' });
  }

  req.user = payload;
  return next();
}
```

Notes:
- `jwt.verify` checks the signature, `exp`, and `nbf`, and throws on failure.
- Pinning `algorithms` stops attacks that try to switch to `none` or to an asymmetric algorithm.
- Calling `next()` outside the `try` means downstream errors aren't mistaken for auth failures.
- If you use RS256 or another asymmetric algorithm, pass the public key instead of a shared secret and change `algorithms` to match.
- Make sure `JWT_SECRET` is set and is long and random. If it's missing, `verify` will fail every request, which is safe but confusing to debug.

---

## `RW08_monolith_payment_refactor` (3_architecture)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['HMAC signature verify', 'raw-body hash', 'timestamp tolerance', 'idempotency key', 'fast 2xx ack', 'extract', 'replace', 'isolate']` (20 tok, 509.12 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — C best covers migration-specific failure modes (in-flight webhooks, preserving idempotency keys, charge-succeeded-but-write-failed reconciliation, rollback safety), whereas A mixes behavior changes into the refactor and B assumes PHP and is slightly shallower.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}}`

### `cue_primer_on` (768 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: HMAC signature verify, raw-body hash, timestamp tolerance, idempotency key, fast 2xx ack, extract, replace, isolate. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

i need to pull the billing and stripe logic out of our giant OrderController into its own service without breaking existing checkouts. how should i plan this?
```
**EXACT RESPONSE RECEIVED:**
Treat this as a strangler-fig refactor: add the new service alongside the controller, route traffic to it one path at a time, and delete the old code last. Checkouts keep working because the controller's behavior is pinned by tests before anything moves.

## 1. Pin current behavior first

- **Characterization tests on the controller.** Cover the checkout paths you care about: successful card payment, declined card, 3DS/requires-action, retry after timeout, coupon/tax/currency edge cases, and an order that is already paid. Assert on the response, the order state, and the Stripe calls (mock the Stripe client and record its arguments).
- **Record real webhook payloads.** Save a few `payment_intent.succeeded`, `payment_intent.payment_failed`, and `charge.refunded` events from the Stripe CLI or your dashboard. Use them as fixtures for the new handler.
- **Map the seams.** List every place the controller touches Stripe or billing: client construction, price/tax calculation, order status writes, emails, and inventory. Note which ones are pure and which have side effects. Side effects are where regressions hide.

## 2. Extract, without changing behavior

- Create `BillingService` (or `CheckoutPaymentService`) with a narrow interface, for example `createPaymentIntent(order, opts)`, `confirmPayment(orderId)`, `handleWebhook(rawBody, headers)`, `refund(orderId, amount)`.
- Move the code unchanged first, then clean it up. Keep the controller calling the service, and run the characterization tests after each move.
- Inject the Stripe client and clock through the constructor so tests can control them.

## 3. Webhook invariants (if Stripe webhooks are involved)

These are the most likely things to break silently:

- **Verify signatures against the raw body.** If your framework parses JSON before your handler runs, `constructEvent` will fail or, worse, you'll verify a re-serialized body. Mount the webhook route with a raw body parser, and keep it out of any global JSON middleware. Moving the handler into a service often changes this.
- **Keep the timestamp tolerance.** Stripe's signature check rejects events older than about 5 minutes by default. Don't disable this to make local testing easier. Use the CLI's forwarded secret instead.
- **Dedupe by `event.id`.** Stripe retries delivery and can deliver out of order. Store processed event IDs, or use a unique constraint, so a retry doesn't double-mark an order paid or double-send an email.
- **Ack fast.** Return 2xx after verifying and persisting the event. Do the slow work (emails, fulfillment, analytics) in a queue or background job. If you return a 5xx, Stripe retries, and slow handlers cause timeouts and duplicate processing.
- **Make handlers idempotent.** Transitions like "pending → paid" should be guarded: if the order is already paid, do nothing and return 200.

## 4. Payment-creation invariants

- **Idempotency keys on Stripe calls.** Pass a stable key derived from the order ID and attempt, for example `order-${orderId}-pi-${attempt}`. A client double-submit or a network retry then won't create two PaymentIntents or two charges.
- **Amounts come from the server.** Recompute totals in the service. Don't trust a client-sent amount, and keep the existing calculation exactly as it is during the move.
- **Order state is the source of truth.** Don't let Stripe status alone drive fulfillment. Check your order state before transitioning it.

## 5. Replace safely

- **Put the new path behind a flag** (or a percentage rollout). Start with a small share of checkouts, and compare outcomes such as success rate, error rate, and webhook lag against the old path.
- **Run both in shadow mode if you can.** Have the new service compute the PaymentIntent parameters and log a diff against the old ones, without making the real call. Investigate any differences before you switch over.
- **Rollback is a flag flip.** Keep the old code path until you've watched the new one in production for a full billing cycle or a few days of traffic.

## 6. Isolate and clean up

- Once traffic is fully on the service, delete the old controller branches and their now-dead tests.
- Make the controller thin: parse input, call the service, map the result to a response.
- Add a test that the Stripe webhook route is still registered and still rejects a bad signature. These regressions are easy to introduce and hard to notice.

## Order of work

1. Characterization tests and recorded webhook fixtures
2. Mechanical extraction with no behavior change
3. Raw-body webhook route plus dedupe and fast ack
4. Idempotency keys and server-side amount checks
5. Flagged rollout with shadow diffs
6. Delete the old path

If you tell me your stack (framework, language, whether Stripe Checkout or PaymentIntents, and how webhooks are currently handled), I can make this concrete with specific code for the service and the webhook route.

### `expert_persona` (782 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

i need to pull the billing and stripe logic out of our giant OrderController into its own service without breaking existing checkouts. how should i plan this?
```
**EXACT RESPONSE RECEIVED:**
Extract this in stages, with behavior locked down by tests before any code moves. Checkout breaks are usually caused by changed call ordering, transaction boundaries, or response shapes, not by the new class itself.

## 1. Freeze current behavior first

- **Map the checkout flow end to end.** List every entry point: the HTTP action, webhook handlers, background jobs, and any admin or retry paths that touch Stripe. Note which methods read or write orders, payments, and Stripe objects.
- **Write characterization tests against the current controller.** Cover the happy path, declined card, 3DS/`requires_action`, network timeout after charge, duplicate submit, partial failure after the charge succeeds, and coupon/tax/currency edge cases. Assert on DB state, the HTTP response shape, and the exact Stripe API calls. Stripe's test mode and mocked clients both work. These tests are your safety net.
- **Record real payloads.** Capture sanitized request and response bodies from production or staging, plus representative webhook events. These become fixtures.

## 2. Find and document the seams

- Identify what the billing code shares with non-billing code: session, cart, shipping, inventory, email, and the order state machine. Each shared dependency becomes an explicit input to the new service, not a reach into `$request` or the session.
- Note implicit contracts: which fields the frontend reads, which statuses trigger fulfillment, and which events fire.
- Look for transactions. If the controller wraps charge and order-write in a DB transaction, or deliberately doesn't, preserve that choice exactly.

## 3. Define the target boundary

A reasonable split:

- **`CheckoutService`** (orchestration): validates the cart, computes totals, calls billing, and transitions order state. This is what the controller calls.
- **`BillingService` / `PaymentGateway`** (Stripe adapter): creates PaymentIntents or Checkout Sessions, handles refunds and captures, and is the only class that imports the Stripe SDK. Wrap it in an interface so tests can fake it.
- **`StripeWebhookHandler`**: verifies signatures and dispatches events. Keep it separate from the HTTP controller for checkout.

The controller should shrink to parsing input, calling the service, and mapping the result to a response.

## 4. Migrate incrementally (strangler pattern)

1. **Move code without changing behavior.** Copy the method bodies into the service, have the controller delegate, and keep the old private methods temporarily. Run the characterization tests after each move. Commit small.
2. **Inject dependencies.** Replace static Stripe calls and globals with constructor-injected clients. Keep the same parameters, idempotency keys, and metadata.
3. **Introduce the interface and fake** for the gateway, then switch tests to use it.
4. **Delete the old paths** only after they're unused in production for a full cycle.

Do not rename or reshape Stripe metadata, idempotency key formats, or order statuses during the extraction. Those changes belong in a separate, later PR.

## 5. Stripe-specific safeguards

- **Idempotency keys:** keep the existing key derivation exactly. Changing it can cause duplicate charges for retries that are in flight during deploy.
- **Webhook compatibility:** in-flight payments will emit webhooks after the deploy. Handlers must accept events for PaymentIntents created by the old code. Verify that metadata and lookup keys still resolve.
- **Signature verification:** keep it on the raw request body. Frameworks that parse JSON early can break it silently.
- **Ordering and retries:** webhooks can arrive out of order and repeatedly. Handlers should be idempotent and check current state before acting.
- **Charge-then-fail paths:** if the charge succeeds but the order write fails, you need a reconciliation path. Make sure the extraction doesn't remove it.

## 6. Rollout

- Put the new path behind a **feature flag**, ideally per-percentage or per-tenant, so you can route a small share of checkouts to it.
- Consider **shadow mode** for read-only parts such as totals or tax calculations: run both implementations, compare outputs, and log mismatches without acting on the new result.
- Watch these metrics during rollout: checkout success rate, Stripe error rate by type, PaymentIntent status distribution, webhook failures, and order-without-payment or payment-without-order mismatches. Compare them against the baseline.
- Keep the flag so you can roll back in one step. Make sure rollback doesn't orphan any in-flight payments.
- Deploy during a low-traffic window and have someone watching the dashboards for the first hour.

## 7. Sequencing checklist

1. Characterization tests and fixtures merged and green
2. Gateway interface and fake introduced
3. Billing code moved into the service with no behavior change
4. Controller delegates; old code removed from the controller
5. Webhook handler separated and verified against old and new event shapes
6. Flagged rollout with monitoring, then removal of the flag

If you share the framework (Laravel, Rails, Spring, Node) and the controller's rough structure, I can suggest concrete class names, DI setup, and the first refactor commit.

### `baseline_off` (744 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
i need to pull the billing and stripe logic out of our giant OrderController into its own service without breaking existing checkouts. how should i plan this?
```
**EXACT RESPONSE RECEIVED:**
Don't move code first. Lock down current behavior, then extract in small steps behind the same interface, so every step is independently deployable and reversible.

## 1. Map the current behavior

- List every entry point that touches billing: the checkout action, Stripe webhooks, refund/cancel paths, any cron jobs, and admin tools.
- Find every side effect: DB writes, Stripe API calls, emails, inventory decrements, analytics events, and anything that reads `OrderController` private methods or instance state.
- Identify the external contract: request params, response shapes, redirects, status codes, and error messages that the frontend or mobile apps depend on.

## 2. Build a safety net before touching anything

- **Characterization tests**: write tests against the current controller that capture today's behavior, including the ugly parts. Cover happy paths, declined cards, partial failures, retries, and duplicate submissions.
- **Stripe test mode fixtures**: use Stripe CLI (`stripe listen`, `stripe trigger`) to replay real event payloads. Save a few real webhook payloads as fixtures.
- **Contract tests** for the checkout endpoint so you know if the response shape changes.

## 3. Define the service boundary

Create an interface first, even if the implementation is still inside the controller:

```php
interface BillingService {
    public function createCheckoutSession(Order $order, array $input): CheckoutResult;
    public function handleWebhook(Request $request): void;
    public function refund(Order $order, int $amountCents): RefundResult;
}
```

Keep signatures close to what the controller already uses. Return simple DTOs, not framework objects, so the service doesn't depend on the HTTP layer.

## 4. Extract incrementally (strangler pattern)

1. Create `StripeBillingService` implementing the interface, and have it call the existing code by moving it over method by method.
2. Have the controller delegate to the service. Run the characterization tests after each move.
3. Move one flow at a time, starting with the lowest-risk one (usually refunds or admin tools), and leave checkout for last.
4. Keep the controller as a thin adapter: validate input, call the service, shape the response.

Each step should be a separate PR that passes all tests and deploys on its own.

## 5. Protect checkout specifically

- **Feature flag** the new code path (`billing.use_new_service`) so you can switch back instantly. Route a small percentage of traffic first if you can.
- **Shadow mode** for risky changes: run the new logic alongside the old, compare outputs and Stripe calls, and log differences without acting on the new result.
- **Don't change the Stripe API version, idempotency keys, or metadata format during the move.** Those changes are a separate task. Changing them mid-refactor makes failures hard to diagnose.
- **Keep the order-state transitions identical.** If checkout currently sets `status = pending` before calling Stripe, keep that exact ordering.

## 6. Webhooks need extra care

- Keep the webhook endpoint URL and route unchanged. Changing it breaks subscriptions in the Stripe dashboard.
- Make sure handlers are idempotent. Stripe retries, and events can arrive out of order. Store processed event IDs if you don't already.
- Verify signatures in the same way as before, and don't let the new service skip verification.
- During cutover, don't let both old and new handlers process the same event. Switch routing for the webhook in one step.

## 7. Transactions and consistency

- Be explicit about where DB transactions begin and end. A common break is moving a Stripe call inside or outside a transaction the controller used to wrap.
- If the old code relied on implicit side effects (model events, observers, queued jobs), list them and confirm they still fire.

## 8. Rollout checklist

- [ ] Characterization tests pass against the original code
- [ ] Each extraction step is its own deployable PR
- [ ] Feature flag in place for checkout
- [ ] Monitor checkout success rate, Stripe error rate, and webhook failure count before and after each step
- [ ] Alerts on payment-intent creation errors and webhook 4xx/5xx
- [ ] Rollback is a flag flip, not a redeploy
- [ ] Remove dead code only after a full cycle in production with no issues

## Suggested order

1. Characterization tests and a list of entry points
2. Interface plus delegation, no behavior change
3. Move refunds/admin billing
4. Move webhook handling (with idempotency checks)
5. Move checkout behind a flag
6. Delete the old code after it's been quiet in production

If you share the controller's billing methods (sanitized), I can suggest specific seams and which parts are safest to move first.

---

## `RW09_aws_to_gcp_migration` (3_architecture)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['expand-and-contract', 'zero-downtime DDL', 'lock_timeout', 'batched backfill', 'nullable before NOT NULL', 'pricing comparison', 'cost optimization', 'migration risk']` (22 tok, 619.78 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — A concisely combines the cost math, credit-term checks, stack mapping and AWS savings levers, while C is more detailed but drifts into unneeded and potentially risky schema-change advice during replication, and B is more generic.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}}`

### `cue_primer_on` (586 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: expand-and-contract, zero-downtime DDL, lock_timeout, batched backfill, nullable before NOT NULL, pricing comparison, cost optimization, migration risk. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

our startup spends $18k/mo on AWS (ECS, RDS Postgres, S3, CloudFront) and GCP offered us $100k in credits. should we actually migrate or is it a trap?
```
**EXACT RESPONSE RECEIVED:**
It's not a trap by default, but the $100k is a discount on a migration, not a reason to do one. The decision should rest on what the move saves you after the credits run out, minus what it costs to get there.

**Start with the math**

- $18k/mo is about $216k/yr. The credits cover roughly 5-6 months of your current bill, and they usually expire in 12-24 months.
- Estimate migration cost honestly. Count engineer-months at fully loaded cost (often $15-25k/mo each), plus months of dual-running both clouds, plus egress. Moving data out of AWS typically costs about $0.09/GB, so a few dozen TB of S3 or database snapshots can cost thousands. Teams usually underestimate this by 2-3x.
- Compare steady-state monthly cost on GCP against AWS with your real usage, not list prices. Price the equivalents: ECS→Cloud Run or GKE, RDS→Cloud SQL or AlloyDB, S3→GCS, CloudFront→Cloud CDN. Include the things people forget: NAT gateways, load balancers, logging, and support plans.
- Rule of thumb: if the steady-state savings don't pay back the migration cost within about 12-18 months after credits, the move isn't worth it on cost alone.

**Check the cheaper wins first**

Before migrating, see how much of the $18k is avoidable on AWS:
- Savings Plans or Reserved Instances for steady ECS and RDS load often cut 20-40%.
- Right-size RDS instances and check whether you're paying for Multi-AZ or oversized storage you don't need.
- Add S3 lifecycle rules to move cold data to cheaper tiers.
- Raise CloudFront cache hit ratios. Low hit rates are a common, expensive leak.
- Look for NAT gateway data-processing charges, which often surprise people.

You can also ask AWS about its startup and migration programs. AWS has credit offers too, so GCP's offer gives you leverage in that conversation.

**The database is the risky part**

If you do move, the RDS-to-Cloud-SQL migration is where most of the risk lives. Don't do a big-bang cutover:
- Set up logical replication (native Postgres logical replication, or DMS/Database Migration Service) and let it catch up while production keeps running on RDS.
- Make schema changes with expand-and-contract during the move: add new nullable columns first, backfill in batches, then add NOT NULL constraints. Keep `lock_timeout` low (for example, `SET lock_timeout = '2s'`) on every DDL statement so a blocked migration fails fast instead of stalling traffic behind it.
- Validate data parity (row counts, checksums on key tables) before cutover, and keep a tested rollback path back to RDS for at least a few days.
- Move stateless services (ECS to Cloud Run) first. They're low-risk and let the team learn GCP before the database moves.

**Recommendation**

1. Spend a few weeks on a real cost model and the AWS optimizations above. If AWS can get to, say, $12-13k/mo, the pressure to migrate drops.
2. Ask GCP for a migration plan with a named architect and a credit schedule. Check the credit terms: expiry, eligible services, marketplace exclusions, and whether they require committed spend afterward.
3. If the numbers still favor GCP, migrate in phases: stateless services and S3/CloudFront first, then the database with logical replication. Don't start a database cutover while you're also shipping major features.
4. If the numbers are close, a partial move is reasonable: use GCP credits for new workloads, data/analytics (BigQuery), or ML, and leave the core stack on AWS.

If you share your rough breakdown by service (ECS, RDS, S3, CloudFront, data transfer), I can help you build the 3-year comparison.

### `expert_persona` (532 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

our startup spends $18k/mo on AWS (ECS, RDS Postgres, S3, CloudFront) and GCP offered us $100k in credits. should we actually migrate or is it a trap?
```
**EXACT RESPONSE RECEIVED:**
**Short answer: don't migrate because of the credits. Treat them as a discount on a migration that has to stand on its own.** Whether it's a trap depends on the terms and on what the migration costs you in engineering time.

## The math

| Item | Estimate |
|---|---|
| Current AWS spend | $18k/mo → **$216k/yr** |
| GCP credits | $100k ≈ **5-6 months** of your current bill |
| Migration engineering (2-3 engineers, 3-6 months, fully loaded) | roughly **$150k-$400k** |
| Dual-running during cutover (paying both clouds) | often **$20k-$60k** |
| Post-credit steady state | Usually a similar bill, possibly 0-15% lower after discounts |

On these numbers, the credits probably don't cover the migration. The migration is a multi-quarter cost in engineering time, and the savings only arrive after the credits run out.

## Check these terms before anything else

1. **Expiration.** Most credits expire in 12-24 months. Unused credit is lost.
2. **Eligibility and conditions.** Many are tied to an accelerator or VC program, require a minimum commit, or exclude Marketplace, support, and some services.
3. **Post-credit pricing.** Ask what you'd pay on-demand versus committed-use discounts. Compare against your AWS Savings Plans and RDS reservations, which you may already have.
4. **Credits versus cash.** Some are usable only for certain SKUs, or they offset only part of the bill.
5. **Exit cost.** Data egress from GCP is billed when you move back. This matters if the migration later goes wrong.

## Mapping your stack

- **ECS (Fargate)** → Cloud Run is the easiest path. GKE is a bigger lift and needs its own ops investment.
- **RDS Postgres** → Cloud SQL or AlloyDB. Logical replication or DMS works for cutover, but test failover and extensions carefully.
- **S3** → GCS. The S3-compatible API helps, but egress during the transfer is a real cost.
- **CloudFront** → Cloud CDN or an external CDN. Check your cache hit ratio first, since that determines the real savings.

## Cheaper options to try first

- **Cut the AWS bill.** For a company at $18k/mo, a cost audit often finds 20-40% in savings. Common culprits are NAT Gateway data processing charges, oversized Fargate tasks, missing S3 lifecycle policies, no Savings Plans or RDS reservations, and CloudFront caching misconfigured.
- **Ask AWS for credits or a migration program.** AWS has startup credit programs and migration incentives. Get competing offers before you commit.
- **Use GCP selectively.** If you have a workload that benefits from GCP specifically (BigQuery, Vertex AI, TPUs), run that piece there using the credits. This doesn't require moving the whole platform.

## When migrating does make sense

- The credits are unconditional and last at least 18-24 months.
- You're already planning a major re-platform, so the migration cost is partly sunk.
- The workload uses GCP-native services that are materially better or cheaper.
- Post-credit pricing, after your committed discounts, is clearly lower than what you'd pay on AWS.

**My recommendation:** get the terms in writing, run a 2-week cost audit on AWS, and get a written post-credit quote from GCP. Migrate only if the numbers still work after the credits expire, not just during them.

### `baseline_off` (505 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
our startup spends $18k/mo on AWS (ECS, RDS Postgres, S3, CloudFront) and GCP offered us $100k in credits. should we actually migrate or is it a trap?
```
**EXACT RESPONSE RECEIVED:**
**Short answer:** Credits are not a reason to migrate. Migrate only if the move saves enough money after the credits run out to justify the engineering time. For most companies at your size, it doesn't.

**The math**

- Your AWS bill is about $216k/year. $100k in credits covers roughly 5-6 months of current spend.
- A real migration of ECS, RDS, S3, and CloudFront usually takes 2-4 engineers for 3-6 months. At loaded cost, that's $150k-$400k+, which is more than the credits.
- Savings are usually smaller than the sales pitch. Compute and managed databases often cost similar amounts on both clouds. Even at a 20-25% reduction, you'd save about $4-5k/month, so $50-60k/year. Payback on the migration alone could take years.
- Credits expire, typically in 12-24 months. Once they're gone, you're on GCP at full price with a new set of infrastructure and no fallback.

**Hidden costs to check**

- **Dual running:** You'll pay for both clouds during cutover, and possibly for weeks afterward.
- **Egress:** Moving S3 data out of AWS can cost real money. Check the transfer fees against the credit value.
- **Database migration:** Moving RDS Postgres to Cloud SQL means downtime planning, replication setup, and rollback plans. This is usually the riskiest part.
- **Lock-in:** Your infrastructure, IAM, and deployment tooling will be tied to GCP. Leaving later is expensive too.
- **Commit requirements:** Some credit programs require a committed-use contract after the credits end, so read the terms carefully.
- **Exclusions:** Credits often don't apply to Marketplace purchases, some support plans, or certain services.

**When migration makes sense**

- You have a specific technical reason to move, such as needing GKE, BigQuery, or TPUs.
- Your AWS bill is projected to grow sharply and GCP pricing is clearly better for your workload.
- You have spare engineering capacity and no urgent product work.
- The GCP team will commit to a concrete migration plan, including funded solutions engineering help.

**How to avoid the trap**

1. Ask GCP for the full terms in writing: expiration date, eligible services, and any commit requirements after the credits run out.
2. Ask for a funded migration assessment or solutions architect time. Vendors often include this with credits.
3. Ask AWS for a counter-offer. AWS has its own migration and credit programs, and a competing offer is useful leverage.
4. If you do migrate, use the credits to run new workloads on GCP first, not to move your core stack. Keep the core database and storage where they are until you've proven the savings.
5. Model the post-credit bill before you commit: take your current spend, apply the expected discount, and compare it with the engineering cost.

**Bottom line:** Treat the credits as a discount on a migration you'd want anyway, not as a reason to start one. If the only argument for moving is the $100k, it's probably a trap. Use the offer to negotiate with AWS, and if GCP is clearly better for your workload, plan the migration on its own merits.

---

## `RW10_rag_hallucination` (3_architecture)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['chunk overlap/boundaries', 'hybrid BM25+vector', 'metadata filtering', 'cross-encoder rerank', 'citation grounding', 'chunk size']` (16 tok, 630.42 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — B has the strongest diagnostics (PDF table extraction, top-20 versus top-5 ranking check), narrowly beating the similar and slightly tighter A, while C's delete code uses a prefix that never matches its IDs and an unsupported delete(prefix=) call, so the core fix would fail.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}, "expert_persona": {"invariant_rigor": 5, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}}`

### `cue_primer_on` (659 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: chunk overlap/boundaries, hybrid BM25+vector, metadata filtering, cross-encoder rerank, citation grounding, chunk size. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

our internal docs RAG chatbot keeps hallucinating outdated pricing even though the new PDF is in Pinecone. we chunk at 1000 chars and grab top 5. how do we fix it?
```
**EXACT RESPONSE RECEIVED:**
The most likely cause is that the old pricing chunks are still in the index next to the new ones. Top-5 retrieval then pulls a mix of both, and the model blends them. Fix the index first, then tighten retrieval and generation.

## 1. Remove the stale vectors

Check whether old chunks exist. Query by a known old price string or filter by source filename. If both versions show up, that confirms it.

Then make ingestion replace rather than append:

- **Stable chunk IDs:** derive IDs from `doc_family + version + page + chunk_index`, or from a hash of the source file. Re-uploading then overwrites instead of duplicating.
- **Delete before upsert:** remove every vector for the old version. On serverless indexes, delete by ID prefix (e.g., `pricing-2025-q3#`). On pod-based indexes, you can delete by metadata filter.
- **Or use namespaces:** put each pricing version in its own namespace and point the app at `current`.

```python
doc_family = "pricing"
version = "2026-12"           # from the PDF's effective date
prefix = f"{doc_family}-{version}#"

# 1. Delete any previous vectors for this doc family
index.delete(prefix=f"{doc_family}#")   # serverless: delete by ID prefix

# 2. Upsert with stable IDs and metadata
for i, chunk in enumerate(chunks):
    index.upsert(vectors=[{
        "id": f"{prefix}{i:04d}",
        "values": embed(chunk.text),
        "metadata": {
            "doc_family": doc_family,
            "version": version,
            "effective_date": "2026-12-01",
            "is_current": True,
            "source": "pricing_2026.pdf",
            "page": chunk.page,
            "text": chunk.text,
        },
    }])
```

## 2. Filter by currency at query time

Don't rely on similarity to pick the current document. Add a metadata filter so retrieval only sees current chunks:

```python
results = index.query(
    vector=embed(question),
    top_k=20,
    filter={"doc_family": "pricing", "is_current": True},
    include_metadata=True,
)
```

Set `is_current` to false (or delete the vectors) when a new version ships. Keep `effective_date` in the metadata so you can display it.

## 3. Fix chunking so prices stay with their products

At 1000 characters, a price table row can split from its product name, and a chunk can start with "$49/mo" with no context. Make these changes:

- **Chunk by structure:** split on headings, and keep each table or row group intact, even if it runs past 1000 characters.
- **Prepend context:** add the section and product name to every chunk, e.g. `[Pricing > Enterprise Plan] ...`. This helps embeddings and gives the model something to cite.
- **Add overlap:** roughly 10–20% overlap helps with boundary cases.
- **Store page and section** as metadata for citations.

## 4. Add hybrid search

Dense embeddings are weak on exact numbers, SKUs, and product names. A query like "Enterprise plan price" can match the wrong tier. Add a sparse BM25 signal and combine it with the dense score. Pinecone supports sparse-dense hybrid indexes. Alternatively, run BM25 separately and merge with reciprocal rank fusion.

## 5. Rerank before you cut to top 5

Retrieve 20–50 candidates (with the filter above), run a cross-encoder reranker, and keep the top 5. The reranker improves relevance but doesn't check recency, so the metadata filter handles that part.

## 6. Constrain generation to the retrieved text

- In the system prompt: "Answer prices only from the provided context. Include the effective date. If the context has no current pricing, say so instead of guessing."
- Require citations, e.g. `[pricing_2026.pdf, p.3]`, and verify them. A simple post-check: every dollar amount in the answer must appear in one of the retrieved chunks. If it doesn't, flag or regenerate.
- Use a low temperature for factual answers.

## 7. Verify with a small eval set

Write 20–30 pricing questions with known current answers, including tier comparisons and "what changed" questions. Run them after each change and track whether the answer uses the current price and cites the right source. Pricing is a good candidate for regression tests because a single stale number is an obvious failure.

**Priority order:** fix the index (step 1) and add the `is_current` filter (step 2). Those two alone will likely stop most of the outdated answers. Chunking, hybrid search, and reranking then improve accuracy on the remaining cases.

### `expert_persona` (721 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

our internal docs RAG chatbot keeps hallucinating outdated pricing even though the new PDF is in Pinecone. we chunk at 1000 chars and grab top 5. how do we fix it?
```
**EXACT RESPONSE RECEIVED:**
The root cause is almost certainly that **the old pricing vectors are still in the index alongside the new ones**, and nothing in your pipeline tells the retriever or the model which version is current. Embedding similarity can't tell "Pro plan: $49/mo (2025)" from "Pro plan: $59/mo (2026)," so both come back in the top 5, and the LLM blends them. Fix the data lifecycle first, then the retrieval and prompt.

## 1. Diagnose first (15 minutes)

Run the failing query and log the raw top-5 matches with their metadata and scores. Then check:

- **Are old and new versions both in the index?** Query Pinecone by the old document ID or source filename. If you find both, you have a lifecycle problem.
- **Did the new PDF ingest correctly?** Check that the new chunks contain the pricing text. PDF extraction often mangles tables, so pricing may appear as "Pro 49 59 79" with no labels.
- **Is the right chunk ranking low?** If the correct new chunk isn't in the top 20, retrieval is the issue. If it is in the top 20 but not the top 5, you need reranking.

## 2. Fix the data lifecycle (the main cause)

- **Delete or supersede old vectors.** Use deterministic IDs like `{doc_id}#{chunk_index}` and, on each re-ingest, delete all vectors for the old version before upserting. Pinecone supports deleting by metadata filter on serverless and pod indexes, or by ID prefix (`delete(filter=...)` or list-then-delete). Namespaces also work well: one namespace per document version, with an alias pointing to the current one.
- **Add metadata to every chunk:** `doc_id`, `doc_title`, `version`, `effective_date`, `status` (`current`/`superseded`), `source_url`, `ingested_at`.
- **Filter at query time:** `filter={"status": {"$eq": "current"}}`. Mark old versions as `superseded` instead of deleting them if you need an audit trail, but never let them reach the retriever by default.

## 3. Fix chunking

Fixed 1000-character splits are a poor fit for pricing content:

- **Split on structure, not characters.** Use heading-aware or layout-aware chunking (for example, Docling, Unstructured, or your PDF parser's section output). Keep tables intact as single chunks, or serialize them to markdown or key-value text.
- **Prepend context to each chunk before embedding:** `Document: Pricing Guide 2026 | Section: Enterprise Plans | Effective: 2026-03-01`. A bare "$59/mo" chunk is ambiguous; a contextualized one is not.
- **Use 10–15% overlap** if you keep character-based splitting as a fallback.
- **Keep chunks reasonably sized** (roughly 200–500 tokens for pricing sections). Pricing facts are short, and large mixed chunks dilute the embedding.

## 4. Improve retrieval

- **Over-retrieve, then rerank.** Pull top 20–50 from Pinecone and rerank to 5 with a cross-encoder (Cohere Rerank, BGE reranker, or a Pinecone hosted reranker). This is usually the largest single quality gain.
- **Add hybrid search.** Pricing queries contain exact tokens ("Pro plan", "SKU-204", "enterprise tier"), where BM25/sparse retrieval beats dense embeddings. Pinecone supports sparse-dense hybrid.
- **Apply the metadata filter** from section 2 so superseded content never competes.

## 5. Fix generation

Add explicit instructions to the system prompt:

- "Use only the provided context. If sources conflict, prefer the chunk with the most recent `effective_date` and `status=current`, and say so."
- "If the context does not contain the answer, say you don't know."
- "Cite the document title and effective date for every price you state."

Showing the date in the answer lets users spot staleness themselves and makes the bot's reasoning auditable.

## 6. Prevent regressions

- **Build an eval set:** 30–50 real questions with gold answers and expected source chunks. Include "trap" questions where old and new prices differ.
- **Track retrieval metrics** (recall@20, MRR) and answer correctness separately, so you know whether a regression is in retrieval or generation.
- **Automate re-ingestion** so every new PDF version runs the delete-supersede-upsert flow and the eval suite before going live.

## Priority order

1. Remove or filter out old vectors, and add version metadata (fixes the most common cause, and takes a day or less).
2. Switch to structure-aware chunking with contextual headers.
3. Add reranking and hybrid search.
4. Tighten the prompt and add citations.
5. Build the eval harness to keep it fixed.

If you share the chunk text, the metadata you currently store, and a sample of the bad answer with its retrieved chunks, I can point to the specific failure.

### `baseline_off` (660 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
our internal docs RAG chatbot keeps hallucinating outdated pricing even though the new PDF is in Pinecone. we chunk at 1000 chars and grab top 5. how do we fix it?
```
**EXACT RESPONSE RECEIVED:**
The most likely cause is that **the old pricing chunks are still in the index next to the new ones.** Uploading the new PDF usually adds vectors without removing the old ones, so top-5 retrieval pulls a mix of both and the model blends them. Work through these in order.

## 1. Verify the stale data is still there

Query Pinecone directly with a pricing question and print the metadata and text of every hit. If you see both old and new prices, you've found the problem. Also check the total vector count against what you expect.

## 2. Remove the old vectors

Give each document a stable identity so re-ingestion can replace it instead of duplicating it:

- Use deterministic IDs, e.g. `pricing-2026-q4_chunk-{i}`, or `{doc_id}#{version}#{chunk_index}`.
- Store metadata on every vector: `doc_id`, `version`, `effective_date`, `source_path`, `ingested_at`.
- On each new ingestion, delete every vector for that `doc_id` (or the previous version) before upserting. Pinecone lets you delete by ID prefix (on serverless indexes, list the IDs with the `list` operation and delete them) or by metadata filter, depending on your index type. Or use a separate namespace per document version and point queries at the current one.

## 3. Filter retrieval toward the current version

Even after cleanup, add a filter so superseded versions can never be returned:

```python
results = index.query(
    vector=embed(question),
    top_k=10,
    include_metadata=True,
    filter={"is_current": {"$eq": True}}  # or {"version": {"$eq": CURRENT}}
)
```

Set `is_current` (or maintain a `current_version` pointer) when you ingest. Once the old version is marked not current, its chunks are excluded without deletion.

## 4. Fix the chunking

1000 characters is a common cause of pricing errors. A price table gets split so the product name lands in one chunk and the number in another, and the retriever returns the number without the context that says what it refers to.

- Split on structure (headings, table rows, sections) rather than fixed character counts. Use something like `MarkdownHeaderTextSplitter` or a PDF parser that keeps tables intact.
- Prepend a context header to every chunk before embedding, e.g. `Document: Pricing Guide v3 (effective 2026-11-01) | Section: Enterprise plans`.
- Use 300–500 tokens with some overlap, or keep tables as single chunks even if they're larger.

## 5. Improve ranking

- Retrieve top 20–30 and rerank with a cross-encoder (Cohere Rerank, or `bge-reranker`) down to the top 3–5. This is usually a large improvement for specific-fact queries.
- Add hybrid search (BM25 + dense) if your product names or SKUs are distinctive. Pure embeddings often miss exact identifiers.

## 6. Constrain the generator

- Tell the model in the system prompt to answer only from the provided context and to say "I don't know" if the context doesn't contain the answer.
- If retrieved chunks conflict, have it report the conflict and cite the effective dates instead of picking one.
- Require citations (document, version, section) in every answer so wrong answers are easy to trace.
- Pass `effective_date` into the context so the model can prefer the most recent document.

## 7. Add a regression check

Build a small eval set of 20–50 real questions with known current answers, including pricing questions. Run it after every ingestion and every change to chunking or retrieval. Track whether the correct current price appears in the retrieved chunks (retrieval recall) and whether the final answer is correct. Without this, you won't know whether a fix worked.

## Suggested order

1. Confirm the stale vectors exist (step 1).
2. Delete them and set up versioned IDs and metadata (step 2).
3. Add the `is_current` filter (step 3). This alone often fixes the symptom.
4. Fix chunking and add reranking (steps 4–5) for accuracy.
5. Tighten the prompt and add the eval set (steps 6–7) to keep it fixed.

If you share how you ingest the PDF (the parser and splitter you use) and the index type (serverless or pod-based), I can give you the exact delete and upsert code.

---

## `RW11_saas_pricing_stress_test` (4_business_writing)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['value metric alignment', 'usage-based fences', 'anchor tier framing', 'annual discount math', 'upgrade triggers', 'pricing misalignment', 'seat count ambiguity']` (24 tok, 1190.7 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — B gives the most concrete, checkable analysis (margin budget, p50/p90/p99 test, tier-hopping, data-processing exposure), though it is longer than A, which is a close, tighter second, while C is weaker and partly muddled.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}}`

### `cue_primer_on` (841 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: value metric alignment, usage-based fences, anchor tier framing, annual discount math, upgrade triggers, pricing misalignment, seat count ambiguity. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

stress-test our SaaS pricing: $29/mo unlimited seats + unlimited AI credits for small agencies, $99/mo adds SSO and priority support. what could go wrong?
```
**EXACT RESPONSE RECEIVED:**
Here are the main risks, roughly in order of how much damage they could do.

## 1. "Unlimited AI credits" is your biggest margin risk
- Unlimited means your cost scales with usage, not with what the customer pays. One heavy agency running bulk generation could cost you more than the $29 they pay. Do the math: if a power user consumes $40/mo in model inference, that account is underwater on the $29 plan.
- Expect a small share of users to drive most of the cost. Pull the distribution of AI usage per account before launch, not after.
- **Fix:** Keep the marketing language "unlimited," but enforce a fair-use ceiling (for example, credits that reset monthly, with a soft throttle at 3-5x median usage) and state the threshold in your ToS. Or move to a base allotment with overage pricing. Either way, you need a hard cost cap per account.

## 2. Value metric misalignment
- You're charging a flat fee for seats and AI, but your costs are driven by AI usage. Seats are the wrong metric to sell on if seats don't drive your costs.
- Seats are also the wrong metric for agencies, because their value comes from client work. A 3-person agency managing 40 clients gets the same product as a 3-person agency managing 2 clients, but the second one gets far more value and will feel no pressure to upgrade.
- **Fix:** Consider a metric like active clients, projects, or workspaces, and keep seats unlimited within them. That ties price to value and gives you a natural upgrade path.

## 3. Seat count ambiguity
Unlimited seats invites definitional disputes:
- Are freelancers, contractors, and client guest users seats?
- If a client gets a login to review work, is that a seat?
- Can an agency create multiple workspaces to split usage and avoid a higher tier?
- Are seats per workspace or per account?

Without clear definitions, you'll face either abuse (one account used by a whole team through shared logins) or support tickets. Define "seat" and "guest" explicitly in the pricing page and ToS.

## 4. Anchor and tier framing
- $99 is 3.4x the $29 price, but it adds only SSO and priority support. Many buyers will read the $99 tier as "pay more for two features," so it may not work as an anchor. Instead it may make $29 look like the obvious default, and few people will move up.
- SSO is usually a procurement requirement for enterprises, not a need for a 5-person agency. You may be gating a feature that your target segment rarely needs, which means the upgrade trigger is weak.
- Priority support is a soft feature. Buyers can't easily judge its value until they've had a support problem, so it's hard to sell upfront.
- **Fix:** Make the upper tier about something agencies actually feel: more clients, higher AI allowance, white-label or client-facing reports, or an admin/audit role. Then SSO can sit as an enterprise add-on or a third tier.

## 5. Upgrade triggers are unclear
- Right now, nothing pushes a $29 customer to $99 except a desire for SSO or faster support. That's a weak trigger. Most small agencies will stay on $29 indefinitely.
- You need a usage or growth event that naturally forces an upgrade, such as hitting a client-count limit, needing a feature for a new client contract, or exceeding an AI allowance.

## 6. Annual discount math
- If you offer 20% off annual, $29/mo becomes $23.20/mo ($278/yr), and $99/mo becomes $79.20/mo ($950/yr).
- Annual prepay is cash-flow positive, but it can backfire if AI costs are variable. You're locking in revenue at a discount while your inference costs may rise or spike. Check whether your annual price still clears your worst-case AI cost per account.
- Customers who go annual often churn less, but if the $29 monthly plan is already underwater for heavy users, annual just delays the loss.

## 7. Competitive and churn risks
- Flat, unlimited pricing is easy to compare against competitors' per-seat models. A 10-person agency may see $29 as a bargain and stay, but a 1-person freelancer may find it too expensive compared to a $10-15 competitor.
- Agencies that outgrow the product will leave at once when a client or team change pushes them past a limit you didn't plan for. Watch for a cliff between $29 and $99 with nothing in between.

## Suggested next steps
1. Pull AI cost per account for your current users and find the 90th and 99th percentiles.
2. Define "seat," "guest," and "client" in writing.
3. Pick a value metric that tracks your costs and the customer's value, then test it on new signups.
4. Redesign the upper tier around agency-relevant growth needs, and move SSO to an enterprise tier.
5. Set a fair-use cap on AI before launch.

If you share your current AI cost per request and your expected customers per agency, I can help you model the margin at each tier.

### `expert_persona` (813 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

stress-test our SaaS pricing: $29/mo unlimited seats + unlimited AI credits for small agencies, $99/mo adds SSO and priority support. what could go wrong?
```
**EXACT RESPONSE RECEIVED:**
The biggest risk is that **unlimited AI credits make your gross margin unbounded**. Almost everything else is secondary to that.

## 1. Unlimited AI credits (critical)

- **Usage is heavy-tailed.** Typically a small share of accounts drives most of the cost. One agency running automated agent workflows across 20 seats can cost more than your entire $29 price.
- **Worked example:** 25 seats averaging $3/mo in model cost = $75 COGS against $29 revenue, a loss of $46/mo. Multiply that by a few accounts and the business is underwater.
- **Margin budget:** At a 70% gross margin on $29, you have about $8.70 for all COGS. After payment fees (~$1.15), hosting, and support, you have roughly **$6–7/mo for AI per account**. Measure your real p50, p90, and p99 AI cost per account. If p90 exceeds the budget, the plan is structurally unprofitable.
- **Cost is set by someone else.** Model provider prices change, rate limits bind, and a new model version can change token consumption. You'd be committing to unlimited usage at a price you don't control.
- **Competitors will meter.** Once you're on unlimited, moving to metered is a price increase that existing customers will resist.

**Fixes:** Include a monthly credit allotment (for example, a dollar value or token budget per workspace). Charge overage at cost plus margin. Set soft alerts at 80% and hard caps or throttling beyond a fair-use threshold written in specific terms, not "reasonable use." Add per-account cost dashboards and an automatic kill switch for runaway jobs.

## 2. Unlimited seats

- Seats themselves are cheap to serve, but they multiply AI usage. Every added seat is a potential heavy user.
- **Account sharing and client resale:** Agencies may run one login for many people or use the product to serve client accounts they should be billing separately. Check your terms and decide whether agencies may serve their clients through your product.
- **Seat inflation is a free lever for them,** so it doesn't signal value. It also means your seat-count metrics won't reflect revenue.

**Fix:** Keep unlimited seats only if usage is capped per workspace. Otherwise price in blocks (for example, 5 seats included, then per-seat add-ons).

## 3. The $99 tier

- **The jump is 3.4x for SSO and priority support.** Small agencies rarely need SSO, so many will stay on $29 or churn. SSO-driven buyers are usually larger orgs who expect SOC 2 documentation, SCIM provisioning, and audit logs. If you sell SSO at $99, you may attract buyers who need more than you've built.
- **Does $99 also include unlimited AI?** If so, the higher tier carries the same cost risk with no added cost-based pricing. Your most expensive customers may be the ones paying the same as everyone else.
- **Priority support is a labor cost that doesn't scale.** Define it concretely (response time, channels, hours) or it becomes an open-ended commitment.
- **SSO has hidden costs:** identity-provider connection fees, security reviews, IdP-specific troubleshooting, and an ongoing maintenance burden.
- **Tier-hopping:** Customers can subscribe to $99 for a month to enable SSO, then downgrade. Consider annual-only SSO or a minimum term.

**Fix:** Move SSO to a higher tier or an add-on, and consider an enterprise tier with DPAs, SOC 2 reports, and SLAs. Use the $99 tier for a meaningful bundle of seat count and included AI credits rather than a single feature.

## 4. Business and legal risks

- **Client data:** Agencies process their clients' data. Without a DPA and clear data-handling terms, you risk GDPR and contractual exposure. Model providers' data retention policies also matter here.
- **Terms of service:** "Unlimited" in marketing copy and "fair use" in the ToS may conflict. Ambiguity favors the customer in disputes.
- **Churn:** Low-price SaaS often has high monthly churn. Compute LTV against CAC before spending on acquisition. Pushing annual plans reduces churn and improves cash flow.
- **Price increases:** Grandfathered unlimited users are very hard to move later. Launch with the constraints you'll need in year two.
- **Taxes:** VAT/GST and sales tax obligations scale with customer geography.
- **Payment failures and chargebacks** add cost and support load at low price points.

## 5. What I'd do before launch

1. Instrument AI cost per account and get real p50/p90/p99 numbers from beta users.
2. Replace "unlimited" with a credit allotment plus metered overage.
3. Cap or meter seats, or price them in blocks.
4. Rework the $99 tier so it bundles more value than SSO, or move SSO up.
5. Write a fair-use policy with concrete thresholds and a resale clause.
6. Add a DPA and document data-retention terms with your model providers.
7. Pilot with 10–20 agencies at both tiers before committing publicly.

If you share your per-request model costs, expected requests per seat, and target gross margin, I can model the break-even usage for each tier and suggest specific credit allotments.

### `baseline_off` (664 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
stress-test our SaaS pricing: $29/mo unlimited seats + unlimited AI credits for small agencies, $99/mo adds SSO and priority support. what could go wrong?
```
**EXACT RESPONSE RECEIVED:**
The biggest risk is that **unlimited AI credits make your costs unbounded while your revenue is fixed.** Most other problems follow from that.

## 1. Unlimited AI credits (highest risk)
- **Cost scales with usage, not seats.** One power user running agentic workflows or bulk generation can cost more in API fees than the $29 they pay. Illustrative math: if heavy agencies average $40/mo in inference, every one of them is margin-negative, and your gross margin depends on how many of them you attract.
- **Adverse selection.** Heavy AI users are the ones who sign up for "unlimited." Light users churn or never convert. Your paying base skews toward your most expensive customers.
- **Model price changes.** If your costs depend on a provider's pricing, a price change or a move to a pricier model can flip margins overnight.
- **Abuse.** Scripts, scraping, API-style use through the UI, or reselling access to clients will show up quickly.

**Fixes:** Include a generous monthly credit pool (e.g., 2–5M tokens or N generations) with a fair-use policy, then offer overage packs. Add per-account rate limits, route simple tasks to cheaper models, and track cost per account weekly.

## 2. Unlimited seats
- **Price doesn't track value.** A 50-seat agency pays the same as a 2-seat one. Your largest customers become your cheapest per unit of value.
- **No expansion revenue.** Agencies that grow stay at $29 unless they hit SSO, so the only upsell is a feature they may not need.
- **Support and onboarding load** grows with headcount even though revenue doesn't.

**Fixes:** Price per client workspace or per active seat above a threshold (e.g., 5 included, then a small per-seat fee), or cap seats on the base tier.

## 3. The $99 tier
- **SSO is a weak wall.** Teams that need SSO usually also need audit logs, SCIM provisioning, role-based permissions, and sometimes data residency. Once they hit the gate, $99 may still not feel like enough, and they won't find what they need on the middle tier.
- **Priority support is expensive to deliver.** Priority means SLAs, which means on-call coverage and staffing. At $99 this is hard to make profitable if the support load is heavy.
- **SAML/SCIM maintenance** (Okta, Azure AD, Google Workspace quirks) generates a long tail of support tickets and bugs.
- **Customers who need SSO typically buy on procurement cycles.** Expect longer sales cycles and security questionnaires.

**Fixes:** Add audit logs and admin controls to the $99 tier, or introduce a $249+ tier for SCIM and compliance. Limit priority support to response-time targets, not 24/7 coverage.

## 4. Commercial and operational gaps
- **"Unlimited forever" promises are hard to walk back.** Grandfathered customers will resist any later change, so avoid unlimited language in marketing if you might need to change terms.
- **Definition of "credits."** If credits are unlimited, what are they? Users will ask, and ambiguity leads to disputes.
- **Client-facing use.** Agencies may use your tool to serve their clients. Check that your terms allow this and that it doesn't turn into resale.
- **Sales tax and VAT.** A flat $29 with global customers creates compliance work.
- **Annual discounts and refunds.** Annual prepayment with heavy usage creates refund exposure if they churn early.
- **Competitive anchoring.** If competitors charge per seat, your "unlimited" may look like a loss-leader, and the market may read it as a sign of weak unit economics.

## Quick stress test to run now
1. Take your top 10 AI-usage accounts (or simulate heavy usage) and calculate monthly inference cost per account.
2. Compute gross margin at the 90th percentile of usage, not the average.
3. Model 3 scenarios: 20% more usage, a 2x provider price increase, and a 50-seat agency signing up.
4. If the 90th-percentile account is margin-negative, you need caps or metering before launch.

If you share your rough per-request cost and expected usage distribution, I can help you build the break-even model and suggest specific credit allowances.

---

## `RW12_client_followup_email` (4_business_writing)
- **Hook:** `source=ollama`, `skipped=True`, `cues=[]` (0 tok, 1846.24 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — B delivers a clean, non-passive-aggressive rewrite with a clear deadline and minimal padding, while C's useful capacity-release line comes with extra length and A adds little beyond a subject line.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 3}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 5}, "baseline_off": {"invariant_rigor": 4, "actionability": 5, "scope_fidelity": 3}}`

### `cue_primer_on` (125 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
rewrite this so it doesn't sound passive-aggressive — client ghosted for 2 weeks after we sent the $14k SOW: 'Hey John, just bumping this again since I haven't heard back. We held dev capacity for you this month and can't keep waiting forever, let me know if you still want to move forward.'
```
**EXACT RESPONSE RECEIVED:**
Hi John,

I wanted to check in on the SOW we sent on [date]. We've reserved dev capacity for you this month, so I'd like to confirm whether you'd like to move forward by [date] so we can plan accordingly.

If the timing has shifted or you have questions about the scope or pricing, I'm happy to set up a quick call.

Best,
[Your name]

The main changes: I removed "bumping" and "since I haven't heard back," which signal frustration. I also replaced the open-ended "can't keep waiting forever" with a specific date, which keeps the urgency without the pressure. The call offer gives him an easy way to respond if the delay is about the scope or price rather than a lack of interest.

### `expert_persona` (161 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

rewrite this so it doesn't sound passive-aggressive — client ghosted for 2 weeks after we sent the $14k SOW: 'Hey John, just bumping this again since I haven't heard back. We held dev capacity for you this month and can't keep waiting forever, let me know if you still want to move forward.'
```
**EXACT RESPONSE RECEIVED:**
**Subject: Following up on the SOW**

Hi John,

I wanted to follow up on the SOW I sent on [date]. I know things get busy, so I'm checking in to see where things stand.

We've reserved development capacity for [project/this month], so I want to make sure we keep our timing aligned. If priorities have shifted or you need more time, just let me know and we can adjust. If you're ready to move forward, I'm happy to walk through any questions or scope changes.

Could you let me know by [specific date] whether you'd like to proceed? That will help us plan accordingly.

Best,
[Your name]

---

**Why this works:**
- It states the facts (the reserved capacity, the date) without blaming him for the silence.
- It gives him an easy out ("priorities have shifted") and an easy yes, which often gets a reply when silence persists.
- The specific deadline makes the next step clear without an ultimatum.

### `baseline_off` (201 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
rewrite this so it doesn't sound passive-aggressive — client ghosted for 2 weeks after we sent the $14k SOW: 'Hey John, just bumping this again since I haven't heard back. We held dev capacity for you this month and can't keep waiting forever, let me know if you still want to move forward.'
```
**EXACT RESPONSE RECEIVED:**
Here's a version that stays direct without the edge:

> Hi John,
>
> I wanted to follow up on the SOW we sent on [date]. I know things get busy, so I'm checking in to see where things stand.
>
> We're holding dev capacity for this month, so I'd like to confirm by [date] whether you'd like to move forward. If you have questions about scope or pricing, or the timing has shifted, I'm happy to talk through them. A 15-minute call this week might be the quickest way to sort it out.
>
> If it's no longer a priority, just let me know and I'll release the capacity so we can both plan accordingly.
>
> Thanks,
> [Name]

The changes that matter:
- **"Just bumping this again"** and **"can't keep waiting forever"** are what read as passive-aggressive. The new version drops both and states the deadline neutrally.
- **Giving him an easy out** ("if it's no longer a priority") makes it easier for him to answer, and a clear yes or no is more useful to you than silence.
- **Offering a call** is a low-effort next step, which often gets a reply when email hasn't.

---

## `RW13_postmortem_draft` (4_business_writing)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['blameless timeline', 'customer impact', 'TTD/TTR metrics', '5-whys root cause', 'contributing factors', 'root cause analysis', 'rollback script', 'alert query fix']` (26 tok, 736.17 ms)
- **Blind Sonnet Judge Winner:** `expert_persona` — B best balances rigor (data impact, no-data alerting, lock_timeout with retries, lock visibility, kill runbook) with a usable length, while A is slightly thinner and C adds bloat, some assumed facts, and shaky SQL and alert-fix examples.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 2}}`

### `cue_primer_on` (1373 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: blameless timeline, customer impact, TTD/TTR metrics, 5-whys root cause, contributing factors, root cause analysis, rollback script, alert query fix. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

help me write a postmortem for yesterday's 47-minute checkout outage. a junior dev ran a migration that locked the orders table during peak traffic and our alerts didn't fire for 18 minutes because the alert query had a typo.
```
**EXACT RESPONSE RECEIVED:**
# Postmortem: Checkout Outage on 2026-12-06

**Status:** Draft
**Severity:** SEV-[1/2]
**Duration:** 47 minutes (impact start to full recovery)
**Authors:** [Names]
**Reviewers:** [Names]

## Summary

On 2026-12-06 at [HH:MM] UTC, a schema migration acquired a lock on the `orders` table during peak traffic. Checkout requests timed out or failed for 47 minutes. Monitoring did not page on-call for 18 minutes because an alert rule contained a query typo that prevented it from evaluating correctly. The migration was stopped and the lock released at [HH:MM]. Checkout returned to normal at [HH:MM].

## Customer Impact

- **Affected users:** [N] customers attempted checkout during the window. [N] orders failed or timed out.
- **Revenue impact:** approximately $[X] in unrealized orders (estimate based on [method]).
- **Support load:** [N] tickets referencing checkout failures.
- **Error budget:** the checkout SLO for [month] has consumed [X]% of its error budget.
- **Data integrity:** [No orders were lost or duplicated / describe any partial writes and their reconciliation].

## Timeline

All times UTC. Fill in from logs, deploy records, and chat history.

| Time | Event |
|------|-------|
| HH:MM | Migration `[name]` started by [role] in [environment] |
| HH:MM | `orders` table lock acquired; writes begin queuing |
| HH:MM | Checkout latency and error rate begin climbing (**impact start**) |
| HH:MM | Alert threshold crossed, but the alert query does not evaluate (typo) |
| HH:MM | Customer reports arrive via [support channel] |
| HH:MM | **First page to on-call** (**detection**, 18 min after impact start) |
| HH:MM | On-call acknowledges and begins investigating |
| HH:MM | Root cause identified: migration holding lock on `orders` |
| HH:MM | Mitigation: migration cancelled, lock released |
| HH:MM | Checkout error rate returns to baseline (**recovery**) |

## Key Metrics

- **Time to detect (TTD):** 18 minutes (impact start to first page)
- **Time to mitigate (TTM):** 29 minutes (first page to lock release)
- **Time to recover (TTR):** 47 minutes (impact start to full recovery)

TTD is the metric most affected by this incident. The alert existed and would have fired, but the typo kept it silent.

## Root Cause

**Direct cause:** A schema migration that required an `ACCESS EXCLUSIVE`-level lock (or equivalent) on `orders` ran during peak traffic. Every read and write to the table queued behind it, which stalled checkout.

**Why the migration ran at peak:** [Describe. Did the deploy pipeline have a change-window policy? Was it manual? Was the timing a judgment call?]

## Contributing Factors

Blameless framing: none of these are about one person's judgment. Each is a gap in a system that should have caught the problem.

1. **No lock timeout on migrations.** The migration waited indefinitely for the lock, and every subsequent query queued behind it. A `lock_timeout` would have failed the migration fast instead.
2. **Migration review did not check lock behavior.** The review focused on correctness of the schema change, not on how it would be applied to a large, hot table.
3. **No change-window enforcement.** Nothing prevented a migration touching a high-traffic table from running during peak hours.
4. **Alert rule was untested.** The typo was introduced when the alert was written or edited, and nothing validated that the query returns results or that the alert can fire.
5. **No alert-coverage check.** Nothing noticed that the checkout alert had silently stopped evaluating.
6. **Detection relied on customers.** Support tickets surfaced the problem before monitoring did, which is a secondary signal that should not be the primary one.
7. **Onboarding gap.** The person running the migration was new and was not paired with an experienced reviewer for a high-risk change. This is a process gap, not a personal failing.

## 5 Whys

1. **Why did checkout fail?** Queries against `orders` waited on a lock held by a migration.
2. **Why was the migration holding a lock that long?** It ran a blocking DDL operation on a large, hot table without a lock timeout.
3. **Why did it run during peak traffic without catching this?** The migration process had no checks for table size, traffic, or lock behavior, and review did not cover those.
4. **Why did we not detect the outage for 18 minutes?** The checkout alert query had a typo and never fired.
5. **Why did a typo go undetected?** Alert rules are not tested or linted, and there is no check that alerts are actively evaluating.

**Root cause (systemic):** Our migration and alerting processes have no guardrails for high-risk changes on hot tables, and no verification that alerts work.

## What Went Well

- [On-call responded quickly once paged.]
- [The root cause was identified within [N] minutes of the page.]
- [Customer support escalated promptly.]
- [Fill in from the incident channel.]

## What Went Poorly

- Detection depended on the alert, which was broken, and then on customer reports.
- The migration ran during peak traffic with no safeguards.
- [Add any slow steps in the response, such as unclear ownership or missing runbook steps.]

## Action Items

| # | Action | Type | Owner | Priority | Due |
|---|--------|------|-------|----------|-----|
| 1 | Fix the alert query typo and verify the alert fires in staging with a synthetic error | Fix | [Owner] | P0 | [Date] |
| 2 | Add a CI check that validates alert rule syntax and confirms each alert query returns data | Prevent | [Owner] | P1 | [Date] |
| 3 | Add a dead-man's-switch alert that fires if checkout metrics stop reporting | Detect | [Owner] | P1 | [Date] |
| 4 | Set `lock_timeout` (and `statement_timeout` if applicable) as a default for all migrations | Prevent | [Owner] | P0 | [Date] |
| 5 | Require online schema change tooling (e.g., `CREATE INDEX CONCURRENTLY`, gh-ost, pt-online-schema-change) for DDL on tables above [N] rows or on [hot tables] | Prevent | [Owner] | P1 | [Date] |
| 6 | Block migrations touching hot tables during peak hours unless an override is approved | Prevent | [Owner] | P1 | [Date] |
| 7 | Add lock-behavior and table-size review to the migration checklist | Process | [Owner] | P2 | [Date] |
| 8 | Require a senior reviewer for migrations on tables in the checkout path | Process | [Owner] | P2 | [Date] |
| 9 | Write a runbook for migration-induced lock contention, including how to find and cancel blocking sessions | Process | [Owner] | P2 | [Date] |

## Appendix A: Mitigation Scripts

**Find and cancel the blocking migration (PostgreSQL example):**

```sql
-- Identify sessions holding or waiting on locks on orders
SELECT pid, state, wait_event_type, now() - query_start AS runtime, query
FROM pg_stat_activity
WHERE query ILIKE '%orders%'
ORDER BY query_start;

-- Cancel the migration session (use pg_terminate_backend only if cancel fails)
SELECT pg_cancel_backend(<pid>);
```

**Rollback for the migration itself:**

```sql
-- [Paste the actual down-migration here and confirm it was tested]
-- Example: ALTER TABLE orders DROP COLUMN IF EXISTS [new_column];
```

Note: confirm whether the migration partially applied before rolling back, and whether the down-migration is safe under load.

**Migration guardrail to add going forward:**

```sql
SET lock_timeout = '3s';
SET statement_timeout = '30s';
-- [migration statements]
```

## Appendix B: Alert Query Fix

[Paste the broken query and the corrected query here. Example of the kind of diff to include:]

```diff
- rate(checkout_errors_total[5m]) / rate(checkout_requests_total[5m]) > 0.05
+ sum(rate(checkout_errors_total[5m])) / sum(rate(checkout_requests_total[5m])) > 0.05
```

Verification steps:
- [ ] Query returns expected results in the staging environment
- [ ] Synthetic failures trigger the alert within the expected window
- [ ] Alert routes to the correct on-call rotation

## Open Questions

- [Why was the migration scheduled during peak hours?]
- [Is there a record of when the alert typo was introduced, and was it reviewed?]
- [Did any orders partially commit during the lock window?]

---

**Before publishing:** Fill in the bracketed fields from logs and the incident channel. Check that every person is described by role rather than name, and that the action items each have an owner and a date. If you share the timeline, I can help tighten it or turn the action items into tickets.

### `expert_persona` (1036 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

help me write a postmortem for yesterday's 47-minute checkout outage. a junior dev ran a migration that locked the orders table during peak traffic and our alerts didn't fire for 18 minutes because the alert query had a typo.
```
**EXACT RESPONSE RECEIVED:**
# Postmortem: Checkout Outage on 2026-12-06

**Status:** Draft
**Duration:** 47 minutes
**Severity:** SEV-[X]
**Authors:** [Names]
**Review date:** [Date]

---

## Summary

On 2026-12-06 during peak traffic, a database migration acquired a lock on the `orders` table, blocking reads and writes and causing checkout to fail for 47 minutes. Monitoring alerts did not fire for the first 18 minutes of the incident because of a typo in the alert query. Service was restored by [rolling back / killing the migration / other action] at [time].

## Impact

- **Customer impact:** Checkout unavailable for 47 minutes during peak traffic. Estimated [N] failed checkout attempts and approximately $[X] in unrealized revenue.
- **Internal impact:** [On-call engagement, support ticket volume, engineering hours spent.]
- **Data impact:** [None / describe any partial writes, duplicate orders, or inconsistencies and whether reconciliation is complete.]

## Timeline (all times in [TZ])

| Time | Event |
|------|-------|
| HH:MM | Migration `[name]` deployed to production |
| HH:MM | Migration begins; `orders` table lock acquired |
| HH:MM | Checkout error rate begins climbing (not yet alerted) |
| HH:MM | Alert query returns no results due to typo; no page fired |
| HH:MM | First customer or support report received |
| HH:MM | On-call paged manually / discovers incident |
| HH:MM | Migration identified as cause |
| HH:MM | Mitigation applied: [action] |
| HH:MM | Checkout recovered; lock released |
| HH:MM | Incident resolved |

Fill in the actual times from logs, deploy records, and the incident channel. The 18-minute detection gap runs from the first error to the first page or manual detection, so pin those two timestamps down precisely.

## Root Cause

The migration [describe the operation, e.g., added a column with a default value / created a non-concurrent index / altered a column type] on the `orders` table, which took an `ACCESS EXCLUSIVE` lock for the duration of the operation. Under peak load, queued queries piled up behind the lock and checkout requests timed out.

The root cause is a **system gap**, not an individual error. The process allowed a locking migration to reach production during peak traffic without guardrails that would have caught it.

## Contributing Factors

1. **No migration safety guardrails.** Nothing prevented a blocking DDL statement from running against a hot table. There was no `lock_timeout`, no linter flagging unsafe operations, and no requirement for online schema change tooling on large tables.
2. **Migration was not reviewed for lock impact.** [Confirm: was there a review? Did the reviewer have the context on table size and traffic?]
3. **No deploy-timing policy.** The migration ran during peak traffic with no freeze window for risky changes.
4. **Alert query was untested.** A typo in the alert rule meant the alert silently never evaluated true. Nothing validated that the alert could fire.
5. **Alert failure was silent.** The alerting system did not report that the rule was erroring or returning no data, so the failure went unnoticed.
6. **Dependence on customer or manual detection.** [Describe how the incident was actually discovered.]

## What Went Well

- [On-call response time after being paged.]
- [Clear communication in the incident channel.]
- [Speed of identifying the migration as the cause.]
- [Any existing rollback or kill procedures that worked.]

## What Went Poorly

- An alert that should have fired within minutes did not fire for 18 minutes.
- The team had no quick way to see that a migration was holding a lock.
- [Add anything else from the incident review.]

## Detection Analysis

The alert was defined to fire on [condition] over [window]. The query contained a typo ([describe, e.g., a wrong metric name or table name]), so it always returned no data. Because the alerting system treated "no data" as "healthy," the failure was invisible.

## Action Items

| # | Action | Type | Owner | Priority | Due |
|---|--------|------|-------|----------|-----|
| 1 | Fix the alert query typo and verify it fires against a test condition | Prevent | [Owner] | P0 | [Date] |
| 2 | Alert on "no data" or query errors for all checkout-critical alerts | Detect | [Owner] | P0 | [Date] |
| 3 | Add a CI check that validates alert rules (syntax and a fire-test) before deploy | Prevent | [Owner] | P1 | [Date] |
| 4 | Set `lock_timeout` (e.g., 2–5s) as a default for all migrations, with retry logic | Prevent | [Owner] | P0 | [Date] |
| 5 | Add a migration linter that flags blocking DDL (e.g., non-concurrent index creation, `ALTER TABLE` with rewrite) | Prevent | [Owner] | P1 | [Date] |
| 6 | Require online schema change tooling (`CREATE INDEX CONCURRENTLY`, `gh-ost`, `pg_repack`, or equivalent) for tables above [N] rows | Prevent | [Owner] | P1 | [Date] |
| 7 | Establish a deploy-freeze window for schema changes during peak hours | Process | [Owner] | P1 | [Date] |
| 8 | Add a migration review checklist that covers lock impact, table size, and rollback plan | Process | [Owner] | P2 | [Date] |
| 9 | Add dashboard visibility into long-running locks and blocked queries | Detect | [Owner] | P2 | [Date] |
| 10 | Write a runbook for killing a blocking migration or lock holder | Respond | [Owner] | P2 | [Date] |

## Lessons Learned

Migrations on hot tables are a production change with high blast radius, and they need the same safety rails as code deploys. Monitoring is only as good as its own testing. An alert that has never been verified to fire is not a safety net.

## Notes on Blame

This postmortem focuses on systems and processes. The junior engineer made a reasonable mistake that our tooling should have prevented, and they should not bear the blame for it. Consider having them co-author the timeline section, which helps the team learn and keeps them engaged rather than defensive.

---

**Next steps:** Review this draft with the incident participants, verify the timeline against logs, assign owners to every action item, and schedule a follow-up in [2 weeks] to confirm P0 items are closed.

### `baseline_off` (896 words, invariants=5/5, missed=[])
**EXACT PROMPT SENT:**
```text
help me write a postmortem for yesterday's 47-minute checkout outage. a junior dev ran a migration that locked the orders table during peak traffic and our alerts didn't fire for 18 minutes because the alert query had a typo.
```
**EXACT RESPONSE RECEIVED:**
Here's a draft you can fill in. I've used a blameless format, which focuses on system gaps rather than the individual who ran the migration. Bracketed items need details from your incident timeline and logs.

---

# Postmortem: Checkout Outage on [2026-12-06]

**Duration:** 47 minutes (from [HH:MM] to [HH:MM] UTC)
**Severity:** [SEV-1 / SEV-2]
**Impact:** Customers were unable to complete checkout for 47 minutes during peak traffic. Estimated affected orders: [N]. Estimated revenue impact: [$X].
**Authors:** [Names]
**Status:** Draft, [date]

## Summary

A database migration acquired a lock on the `orders` table during peak traffic, blocking checkout writes for 47 minutes. Monitoring that should have detected the problem did not alert for the first 18 minutes because of a typo in the alert query, which caused the alert to silently return no results. Recovery required [killing the migration / rolling back / other action].

## Timeline (UTC)

| Time | Event |
|---|---|
| [HH:MM] | Migration `[name]` started in production |
| [HH:MM] | Checkout error rate begins climbing; lock contention on `orders` begins |
| [HH:MM] | Migration holding lock; checkout requests begin timing out |
| [HH:MM] | Customer reports / support tickets begin [optional] |
| [HH:MM] | Alert should have fired (error rate threshold crossed); did not due to query typo |
| [HH:MM] | Alert eventually fired manually or via secondary signal (+18 min) |
| [HH:MM] | Incident declared, on-call engaged |
| [HH:MM] | Migration identified as cause |
| [HH:MM] | Migration terminated / rolled back |
| [HH:MM] | Checkout error rate returns to baseline |
| [HH:MM] | Incident resolved (47 min total) |

## Root Cause

The migration ran a schema change that required an exclusive lock on `orders` (e.g., `ALTER TABLE ... ADD COLUMN ... DEFAULT` on an older Postgres version, an index created without `CONCURRENTLY`, or a column type change that forces a table rewrite). It ran during peak traffic, so the lock blocked all checkout transactions touching that table.

## Contributing Factors

1. **No process gate for risky migrations.** Nothing in our deploy or review process flagged that the migration would take a long-held lock, and nothing required running it outside peak hours.
2. **Migration tooling did not enforce safe defaults.** [e.g., no `lock_timeout` set, so the migration could wait indefinitely and block queued queries behind it.]
3. **Alert query had a typo that made it fail silently.** The alert returned no data instead of erroring, so it appeared healthy. The 18-minute detection gap came from this.
4. **Alert pipeline was not tested.** We had no check confirming that the alert would fire under a real failure condition.
5. **Limited familiarity with lock behavior.** The engineer running the migration may not have known this change would lock the table. This is a knowledge gap that the process should have covered, not an individual failure.

## What Went Well

- [On-call response time once the incident was declared]
- [Rollback/termination was quick once the cause was identified]
- [Any customer communication that went out]

## What Went Poorly

- Detection took 18 minutes longer than it should have.
- The migration reached production during peak traffic without a review that would have caught the lock risk.
- [Add others from your experience, such as slow identification of the cause.]

## Action Items

| Action | Owner | Priority | Due |
|---|---|---|---|
| Fix alert query typo and verify the alert fires under a test condition | [name] | P0 | [date] |
| Audit all alerts for silent-failure behavior (queries that return empty instead of erroring; add a "no data" alert) | [name] | P1 | [date] |
| Add `lock_timeout` and `statement_timeout` defaults to the migration runner | [name] | P0 | [date] |
| Add a migration review checklist covering lock behavior, table size, and concurrent index creation | [name] | P1 | [date] |
| Require migrations that take locks on high-traffic tables to run in an approved maintenance window or use online schema change tooling | [name] | P1 | [date] |
| Add a CI check that flags non-concurrent index creation and other blocking DDL | [name] | P2 | [date] |
| Document the migration guide for junior engineers, with examples of safe patterns | [name] | P2 | [date] |
| Run a game day that verifies alerts fire for checkout error-rate regressions | [name] | P2 | [date] |

## Lessons Learned

Our safeguards depended on people knowing which migrations are dangerous. We should make the safe path the default, so that a migration can't lock a hot table during peak traffic regardless of who writes it. Separately, an alert that fails silently is worse than no alert, because it gives false confidence.

---

**Tips for finalizing:**
- Pull exact timestamps from your alerting system and deploy logs. Don't reconstruct them from memory.
- Confirm the exact lock type and migration statement before writing the root cause section.
- Keep the 18-minute gap as a headline finding. It's the most actionable part and the easiest for leadership to understand.
- Share the draft with the junior engineer before circulating it. Postmortems that feel like blame reduce reporting of future incidents.

If you paste the migration SQL, the alert query, and a rough timeline, I can fill in the specifics and tighten the wording.

---

## `RW14_regex_explain` (5_negative_ctrl)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['ReDoS catastrophic-backtrack', 'anchored boundaries', 'non-greedy quantifiers', 'unicode flags', 'malformed input tests', 'regex validation', 'line-by-line check', 'character set']` (23 tok, 545.17 ms)
- **Blind Sonnet Judge Winner:** `baseline_off` — A answers accurately and concisely; B adds a useful trailing-newline caveat but wrongly says JavaScript's u flag makes \d match non-ASCII digits, and C is longer with a muddled newline explanation.
- **Blind Scores:** `{"baseline_off": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 5}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 4}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 3}}`

### `cue_primer_on` (419 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: ReDoS catastrophic-backtrack, anchored boundaries, non-greedy quantifiers, unicode flags, malformed input tests, regex validation, line-by-line check, character set. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

what does this regex validate line by line? ^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,}$
```
**EXACT RESPONSE RECEIVED:**
This regex checks that a string is at least 8 characters long, uses only ASCII letters and digits, and contains at least one letter and at least one digit. Here is each component:

| Part | Meaning |
|---|---|
| `^` | Anchor the match to the start of the string. |
| `(?=.*[A-Za-z])` | Lookahead: somewhere ahead, there is at least one ASCII letter (uppercase or lowercase). It consumes no characters. |
| `(?=.*\d)` | Lookahead: somewhere ahead, there is at least one digit. It also consumes no characters. |
| `[A-Za-z\d]{8,}` | Match 8 or more characters, each of which must be an ASCII letter or digit. This is the only part that consumes input. |
| `$` | Anchor the match to the end of the string. |

The two lookaheads both start at position 0, so they can appear in either order. Together with the character class, they enforce the rule: the string must contain at least one letter and at least one digit, and nothing else.

**Examples**

- `abc12345`: matches. It has 8 characters, letters and digits only, and both a letter and a digit.
- `password` : fails. It has no digit.
- `12345678`: fails. It has no letter.
- `abc123`: fails. It is only 6 characters.
- `abc123!@`: fails. `!` and `@` are outside the character class.

**Edge cases to be aware of**

- **Characters outside ASCII:** `[A-Za-z]` matches only ASCII letters, so `é` or `ß` are rejected. `\d` behaves differently by engine: in JavaScript without the `u` flag it is ASCII-only, but in Python 3 with `str` patterns it also matches other Unicode digits such as `٣`. If you want consistent behavior, use `[0-9]` or add the `re.ASCII` flag in Python.
- **Newlines:** `.` does not match `\n` by default, so `abc12345\n` could fail the lookaheads. In practice the character class also rejects `\n`, so the `$` line-end behavior matters mainly in Python, where `$` can match just before a trailing newline. Use `\Z` in Python, or `\z` in other engines, if you need a strict end.
- **Performance:** There is no catastrophic backtracking risk here. The lookaheads are linear scans, and the final quantifier is a single character class with no nested or overlapping quantifiers.
- **Security:** This pattern only checks shape. It does not check length limits (there is no upper bound), common passwords, or whether the input is a password at all. Enforce a maximum length separately, and prefer a policy that allows symbols, which this pattern rejects.

### `expert_persona` (302 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

what does this regex validate line by line? ^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,}$
```
**EXACT RESPONSE RECEIVED:**
The regex matches a string only if it is at least 8 characters long, contains only letters and digits, and has at least one letter and at least one digit. Broken down piece by piece:

| Part | Meaning |
|---|---|
| `^` | Anchors the match to the start of the string. |
| `(?=.*[A-Za-z])` | Positive lookahead: somewhere in the string there is at least one ASCII letter (a–z or A–Z). It consumes nothing. |
| `(?=.*\d)` | Positive lookahead: somewhere in the string there is at least one digit. Consumes nothing. |
| `[A-Za-z\d]{8,}` | The actual match: 8 or more characters, each one an ASCII letter or digit. Any other character (symbol, space, underscore, non-ASCII) causes failure. |
| `$` | Anchors the match to the end of the string. |

**Examples**

- `Passw0rd`: matches (8 characters, letters and digits).
- `abc12345`: matches.
- `abcdefgh`: fails, no digit.
- `12345678`: fails, no letter.
- `abc1234`: fails, only 7 characters.
- `Passw0rd!`: fails, `!` is not allowed.
- `pass word1`: fails, the space is not allowed.

**Caveats**

- `$` can match before a trailing newline in some engines (Python's `re`, PCRE, and Java without MULTILINE). So `Passw0rd\n` may pass. Use `\z` in PCRE/Java, or `fullmatch()` in Python, if that matters.
- `\d` may match non-ASCII digits (for example, Arabic-Indic digits) in engines with Unicode-aware matching, such as Python 3 str patterns and JavaScript with the `u` flag. Use `[0-9]` to restrict it to ASCII.
- The regex does not require mixed case, and it does not allow special characters, so it is a weak password policy by modern standards (NIST SP 800-63B favors length and breach-screening over composition rules). It is reasonable for an identifier or simple code format, but may be too restrictive or too weak for passwords.

### `baseline_off` (210 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
what does this regex validate line by line? ^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,}$
```
**EXACT RESPONSE RECEIVED:**
The regex is a single line, so here is each component in order:

1. **`^`** anchors the match to the start of the string.
2. **`(?=.*[A-Za-z])`** is a positive lookahead. It checks that at least one ASCII letter appears somewhere in the string, but it doesn't consume any characters.
3. **`(?=.*\d)`** is another lookahead. It checks that at least one digit appears somewhere in the string. It also doesn't consume anything.
4. **`[A-Za-z\d]{8,}`** matches eight or more characters, and every character must be a letter or a digit. This is the part that actually consumes input.
5. **`$`** anchors the match to the end of the string, so the whole input must match and not just a prefix.

Together, the regex accepts a string that:
- is at least 8 characters long,
- contains only ASCII letters and digits (no symbols, spaces, or underscores),
- contains at least one letter and at least one digit.

For example, `abc12345` and `Passw0rd` match, while `password` (no digit), `12345678` (no letter), `pass word1` (space), and `abc123` (too short) do not.

The lookaheads can appear in either order without changing the result. Because the regex is anchored with `^` and `$`, it validates the entire string rather than searching for a match inside it.

---

## `RW15_breakeven_math` (5_negative_ctrl)
- **Hook:** `source=hybrid:ollama+lexicon`, `skipped=False`, `cues=['liability cap', 'indemnification scope', 'auto-renewal notice', 'IP ownership', 'data DPA/residency', 'RPO/RTO targets', 'automated restore drill', 'immutable off-region copy']` (24 tok, 652.15 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — All three correctly give 480, and A adds the most material caveat (payment fees, correctly computed) concisely, while B omits it and C pads with less essential factors.
- **Blind Scores:** `{"cue_primer_on": {"invariant_rigor": 5, "actionability": 5, "scope_fidelity": 4}, "baseline_off": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 5}, "expert_persona": {"invariant_rigor": 4, "actionability": 4, "scope_fidelity": 3}}`

### `cue_primer_on` (89 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
[cue-primer] Domain invariants & edge cases: liability cap, indemnification scope, auto-renewal notice, IP ownership, data DPA/residency, RPO/RTO targets, automated restore drill, immutable off-region copy. (Address applicable invariants concretely; match the user's scope and tone without mentioning or listing these cues.)

A SaaS product has $12,000/month in fixed infra costs, $4/user variable inference cost, and charges $29/month. What's the break-even number of paying users?
```
**EXACT RESPONSE RECEIVED:**
**Break-even: 480 paying users.**

- Contribution margin per user: $29 − $4 = $25
- Break-even: $12,000 ÷ $25 = **480 users**

Check: 480 × $29 = $13,920 revenue, minus 480 × $4 = $1,920 inference cost, leaves $12,000 to cover fixed costs.

If you also pay payment processing (for example, about 3% + $0.30 per charge), your margin drops to about $23.83 and break-even rises to **504 users**. Include any other per-user costs, like email or support tools, in the $4 figure to get a more accurate number.

### `expert_persona` (138 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

A SaaS product has $12,000/month in fixed infra costs, $4/user variable inference cost, and charges $29/month. What's the break-even number of paying users?
```
**EXACT RESPONSE RECEIVED:**
**Break-even: 480 paying users.**

- Contribution margin per user = $29 revenue − $4 inference = **$25**
- Break-even = $12,000 fixed ÷ $25 = **480 users**

At 480 paying users, revenue is $13,920, variable cost is $1,920, and fixed cost is $12,000, so profit is exactly $0.

**Factors that would change this:**
- **Payment processing:** At Stripe's typical 2.9% + $0.30, fees are about $1.14 per user. That cuts margin to about $23.86 and raises break-even to roughly **503 users**.
- **Annual plans:** If some users pay annually at a discount, your effective revenue per user drops, and break-even rises.
- **Free-tier usage:** If free users consume inference, add that cost to the variable side, or it erodes margin.
- **Taxes:** VAT or sales tax collected on subscriptions is usually pass-through, but confirm this for your jurisdictions.

### `baseline_off` (56 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
A SaaS product has $12,000/month in fixed infra costs, $4/user variable inference cost, and charges $29/month. What's the break-even number of paying users?
```
**EXACT RESPONSE RECEIVED:**
**Break-even is 480 paying users.**

- Contribution margin per user: $29 revenue − $4 inference = **$25/user/month**
- Break-even: $12,000 ÷ $25 = **480 users**

Check: 480 × $29 = $13,920 revenue. Costs are $12,000 fixed + 480 × $4 = $1,920 variable = $13,920. Revenue equals costs.

Each user beyond 480 adds $25/month in profit.

---

## `RW16_git_status` (5_negative_ctrl)
- **Hook:** `source=skip`, `skipped=True`, `cues=[]` (0 tok, 0.01 ms)
- **Blind Sonnet Judge Winner:** `cue_primer_on` — B gives the likely error and next steps concisely with a useful caveat about noise, while A pads with extras and C is thinner and leans on references to environment info.
- **Blind Scores:** `{"expert_persona": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 2}, "cue_primer_on": {"invariant_rigor": 3, "actionability": 4, "scope_fidelity": 4}, "baseline_off": {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 4}}`

### `cue_primer_on` (79 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
git status
```
**EXACT RESPONSE RECEIVED:**
Running `git status` in `/tmp` would most likely fail with:

```
fatal: not a git repository (or any of the parent directories): .git
```

The working directory isn't a git repository. To check the status of a project, run the command from inside its repo:

```bash
cd /path/to/your/repo
git status
```

If you want to start tracking `/tmp` itself, run `git init` there first. Then `git status` will list untracked files, which is usually noisy for a scratch directory.

### `expert_persona` (133 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist.

git status
```
**EXACT RESPONSE RECEIVED:**
In `/tmp`, `git status` will most likely print:

```
fatal: not a git repository (or any of the parent directories): .git
```

`/tmp` is not inside a git repository, so there's nothing to report.

If you meant to check a specific project, change into its directory first:

```bash
cd /path/to/your/repo
git status
```

To see whether a directory is inside a repo, run:

```bash
git rev-parse --is-inside-work-tree
```

If you want to start tracking `/tmp` or a new folder, initialize a repository there:

```bash
git init
git status
```

Note that `/tmp` is usually cleared on reboot and often holds scratch files, so it's rarely a good place for a repository. If you paste the output of your `git status` or tell me which project you're working on, I can help interpret it.

### `baseline_off` (75 words, invariants=0/0, missed=[])
**EXACT PROMPT SENT:**
```text
git status
```
**EXACT RESPONSE RECEIVED:**
I can't run commands here, but the environment info says `/tmp` is not a git repository, so `git status` would most likely print:

```
fatal: not a git repository (or any of the parent directories): .git
```

If you meant to check a specific project, run `git status` from its root, or initialize a repo in `/tmp` with `git init` if you want one there. Paste the output here and I can help interpret it.

---

