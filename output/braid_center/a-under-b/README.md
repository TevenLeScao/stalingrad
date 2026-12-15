# A below B at the center

A local variant of the restored original drawing. The two central A/B crossings that previously placed A above B now place A below B. The other A/B crossing orders are retained, including the two central crossings already below B. A's broad underside passage remains above its smaller topside passage at their self-crossing.

B's lower-center material bank moves up to six degrees toward level, with smooth shoulders over orbit parameters 0.60–0.73. Its centerline stays in place and its material face does not flip. The upper twin and outer reaches retain their banking. At parameter 0.67, the projected deck width grows from 1.902 to 2.359 world units.

The canal's two central depth windows (4 and 10) follow the new metro layering. Other canal crossing rules, the four twist spans, locks, boat and original ink settings are retained. No symmetry assignment or crossing-ink cleanup is applied.

Settings are in `design.json`. Regenerate from the Stalingrad project:

```sh
uv run python sketch_braid_center.py
```

Use `--bank-degrees 4` for an even smaller bank adjustment. The restored original remains the default drawing.

## Full-deck occlusion correction

The renderer now includes the physical underside floor and fascia. All track
components retain exact carrier stations through depth lifts. A full-shell audit
checks rear A arches and girders against the frontmost A deck surface, correcting
the entire rear carrier smoothly when necessary. The current correction lowers
the rear carrier by about 5.24 depth units and gives about 1.0 unit of minimum
clearance over 1,174 checked intervals. This is a geometry correction; no ink
cleanup masks or manual arch deletion are enabled.

`before-occlusion-fix/` retains the previous drawing. The prominent arches of B
remain above A according to this variant's A-under-B rule.
