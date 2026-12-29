# Design notes

## The problem

AI research tools write confident reports. Readers cannot tell which sentences a source really backs.
Quotebound makes each claim carry its own proof, and shows the claims that have none.

## Decisions

| Decision | Why | Cost |
|---|---|---|
| Code checks quotes, not a model | A model can say a made-up quote is real. A text match cannot | Real passages with odd formatting may be dropped |
| Quotes need 8 or more words | A tiny fragment matches almost any page | Some short, valid lines are lost |
| No free-form summary | Every sentence in a report has a status | Reports read as lists of findings |
| One extra search at most | Run time and cost stay predictable | Some true claims stay unverified |
| All claims are judged in one call | Fits free-tier limits | Less thought per claim |
| Smaller model plans and collects, larger model writes and checks | Providers limit each model separately | Two models to configure |
| Limits live in memory | Free and simple on one server | They reset when the server restarts |
| Plain HTTP calls to an OpenAI-style API | Works with many providers | No provider-specific features |

## Limits on what the score means

- The score is supported claims divided by all claims. Partly supported claims do not count.
- "Supported" means the source says it. The source can be wrong.
- The same model writes the claims and judges them, so it can repeat its own mistakes.
  The verifier has not been measured against human labels yet.

## Fetching pages safely

The server opens addresses that come from search results, so each one is treated as hostile.
`backend/app/safe_fetch.py` checks every address and every redirect, refuses private networks,
and connects to the exact IP address it checked. Size, type and time are capped.

## Web text is untrusted

Pages can contain text written to steer the model. Each prompt says that all input is data.
This lowers the risk but does not remove it. Two rules hold whatever the model does: a quote must
exist in the page, and source addresses come only from the search results.
