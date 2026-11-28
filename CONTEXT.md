# Django Mercury

Tier: timeless. This file holds the words Mercury uses and what each one means.
It carries no implementation detail and nothing that decays.

Mercury measures what a block of Django test code costs in trips to the
database, and fails the test when that cost is a bug.

## Language

### What is measured

**Monitored block**:
The code inside one `with performance_monitor():`. Everything Mercury counts, it counts per monitored block.
_Avoid_: session, run, scope

**Round trip**:
One request sent over a network and its answer. A database query is one round trip. A round trip has a kind; the database is the first kind.
_Avoid_: call, hit, request

**Round-trip cost**:
The network wait a monitored block would pay in production: its round trips multiplied by `round_trip_ms`. It is arithmetic, a floor, and says nothing about how long the database works.
_Avoid_: response time, latency, estimate

**Stopwatch time**:
The time a monitored block really took on the machine running it. Reported, and never a reason to fail.
_Avoid_: response time, duration, performance

**Query shape**:
A query with its values removed, so two queries that differ only in their values have the same shape.
_Avoid_: pattern, template, normalized query

### What is a bug

**Repeated query**:
The same query shape, sent from the same line of the project's code, three or more times in one monitored block.
_Avoid_: N+1, loop query

**Exact duplicate**:
The same query with the same values, sent more than once in one monitored block.
_Avoid_: repeat, redundant query

**Row count**:
How many rows one query brought back. A query count cannot see it: one query can return ten thousand rows.
_Avoid_: result size, payload

**Limit**:
A number the developer wrote that a monitored block must not exceed, such as `queries=5`. Mercury invents no limits.
_Avoid_: threshold, budget, default

### How it is configured

**Layer**:
One place a setting can be written. There are three, and the nearest wins: the project's settings, the top of a test file, the `performance_monitor()` call. A layer changes only the keys it names.
_Avoid_: level, scope, override

### How it is run

**Performance test**:
A test that uses `performance_monitor`, itself or through a function in the same file.
_Avoid_: mercury test, benchmark

**Report**:
What Mercury found in each monitored block: plain text in the terminal, and one Markdown file for the whole run when the project asks for one.
_Avoid_: export, summary, output

**Hunt**:
One run of every test with each page load watched and nothing failed, ending in a list of the repeated queries and exact duplicates found, worst first.
_Avoid_: scan, audit, profile, watch mode

## Relationships

- A **performance test** holds one or more **monitored blocks**.
- A **monitored block** has many **round trips**, each with one **query shape** and one **row count**.
- A **repeated query** and an **exact duplicate** fail a monitored block with no **limit** written. Counts and **round-trip cost** fail it only against a **limit**. **Stopwatch time** never fails it.

## Example dialogue

> **Dev:** My page test passes locally in 4 ms. Why is it slow in production?
>
> **Maintainer:** 4 ms is stopwatch time on your laptop, where the database is next door. How many round trips does the monitored block make?
>
> **Dev:** 31.
>
> **Maintainer:** At your `round_trip_ms` of 2, the round-trip cost is at least 62 ms. Is one query shape doing most of it?
>
> **Dev:** One shape, 28 times, all from line 41.
>
> **Maintainer:** That is a repeated query, and it fails with no limit written. Fix the loop, then write `queries=4` as the limit so it stays fixed.
