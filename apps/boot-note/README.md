# Windows restart note

If your PC restarted unexpectedly, use `=bootnote` to copy a short note for support. It saves you from picking fields out of a long log by hand.

In Windows Event Viewer, select one System event. Under Details, copy the XML View. Paste it after `=bootnote`.

```xml
<Event>
  <System>
    <Provider Name="Microsoft-Windows-Kernel-Power" />
    <EventID>41</EventID>
    <Computer>EXAMPLE-PC</Computer>
  </System>
  <EventData><Data Name="BugcheckCode">159</Data></EventData>
</Event>
```

```text
Kernel-Power | ID 41 | BugcheckCode 159
```

The transform reads launcher input and can copy its result to your clipboard. It needs no files or network access.

It keeps selected Windows provider names, event IDs, UTC timestamps to the second and three numeric fields. BugcheckCode stays decimal. Missing or unfamiliar formats can give partial or empty output. Review the result, including the time, before sharing. Mention separately whether this happened on a cold start or a restart. Event 41 alone cannot tell you the cause.
