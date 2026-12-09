# Beat the Timer — Browser & Network Timing Limitations

1. **Server-Authoritative Scoring**:
   When a player taps **START** and **STOP** in their browser, the backend records PostgreSQL timestamps (`started_at` and `stopped_at`). The official `recorded_time_ms` and `difference_ms` (`|recorded_time_ms - 5000|`) are calculated strictly from those server timestamps—never from browser-submitted scores.

2. **Why Browser Scores Are Untrusted**:
   A browser runs on the player's device, so a malicious user could modify JavaScript variables or send a crafted HTTP payload claiming `5000 ms`. Rejecting browser-submitted scores prevents trivial score spoofing.

3. **Inherent HTTP / Mobile Network Limitations**:
   - Because START and STOP travel over Wi-Fi or mobile cellular networks, round-trip latency and jitter (typically 20 ms–250 ms) affect when the server receives each request.
   - The live digital display in the browser uses `performance.now()` for smooth visual feedback, which can differ slightly from the server-measured interval by network latency variance.
   - Therefore, this system ensures **fair, tamper-resistant, server-recorded attempt accounting and ranking** within standard web/mobile network physics, rather than claiming laboratory-grade hardware stopwatch accuracy or impossible anti-cheat guarantees.

