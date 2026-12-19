# Signal Pulse

A live dashboard of the Hacker News front page for founders, brand
strategists, and marketers. Type `=signal-pulse` and Boltex polls the
public HN Algolia API (`https://hn.algolia.com/api/v1/search?tags=front_page`)
every 5 minutes, showing the 30 front-page stories as a list with a
points bar chart, a comment-momentum area chart, and a signal table
(story, points, comments, author, posted time). It saves opening
Hacker News and scanning by hand to spot category, competitor, and
positioning signals early. Zero scripts (`runtime: live`), no API key,
no account. Permissions: network access to `hn.algolia.com` only, and
copying a story title to the clipboard. Requires Boltex 0.1.186+.

Based on the `live-metrics-http` example from Bolt Apps, licensed
under Apache-2.0.
