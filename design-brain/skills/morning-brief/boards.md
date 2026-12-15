# Requirement boards

Use configured Item sources with a board, otherwise the Roadmap from `personal/sources.md`. Ask before converting a single roadmap to multiple sources. Record configured boards via `workbench.py sources`. Preserve any custom filter.

Use the same product and board link as the existing snapshot. For the single roadmap, use its Section as product. Pass one entry per section. Use the exact version from the source only when it reliably identifies the same board contents and filter. With no reliable version, load the current table. A recent-docs search alone cannot prove a board is unchanged.

For a saved tool result parse the Markdown table by header with Python. Keep original headers, including PRD links. Include previous rows even when assignment has changed. Supply only the designer's rows and previously linked rows. `assigned` is optional with the default filter (profile name or alias as a whole word in Designer and Design needed = Yes). For custom filters pass a boolean on each row. Send JSON directly to stdin. On incomplete, truncated, inaccessible or ambiguous data send failed, never an empty replacement.

    python3 "<plugin>/scripts/brief.py" boards --root . <<'JSON'
    {"boards":[
      {"product":"Reports","board":"https://example.org/a","status":"ok","version":"r9","rows":[
        {"columns":{"Name":"Export","Month of Delivery":"2027-03","Owner":"PM","Design Status":"Review"},"assigned":true}]},
      {"product":"Calls","board":"https://example.org/b","status":"failed"},
      {"product":"Inbox","board":"https://example.org/c","status":"unchanged","version":"r7"}]}
    JSON

If a version cannot be reused, fetch the rows. Carry gaps with last successful times into Coverage. The script compares columns and updates bound delivery month, owner and history. Inspect transfers, dropped design needs, missing or ambiguous rows and conflicts. Tell the designer when action is warranted. No automatic column changes or edits to prototypes or remote boards. Newly assigned rows appear in backlog without a requirement folder. Standalone sync reports important changes directly.
