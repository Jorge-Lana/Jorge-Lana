# Night City on Jorge-Lana’s profile

The [profile README](../README.md) embeds the [latest validated SVG](https://raw.githubusercontent.com/Jorge-Lana/Jorge-Lana/city-output/gitworld.svg) and links to the [standalone project](https://github.com/Jorge-Lana/night-city). The filename preserves existing links. Night City V3 collects the GitHub calendar directly. It no longer needs GitWorld, location data or a weather request.

## Read the city

The header shows GitHub's calendar total. The 52 lots and bars use the latest 52 calendar weeks, including the current partial week. These windows can differ at the oldest edge. A tower reflects the week's busiest day on a logarithmic scale relative to the largest visible peak. A park means zero contributions that week. The gold marker identifies the latest week. The streak counts consecutive active weeks ending there.

The four roof styles, distant skyline, train and two supercars are decorative. The map uses the Midnight palette. With reduced motion enabled, supporting viewers hide traffic and stop animated lighting.

## Update path

[GitHub City](../.github/workflows/city.yml) runs on the profile's main branch daily at 06:23 UTC (03:23 in São Paulo, 02:23 in Cuiabá), on manual dispatch and on changes to that workflow file. The separate Snake workflow still owns the `output` branch.

1. A read-only job runs the [generator](https://github.com/Jorge-Lana/night-city/blob/38fe5a0fd1d690c52c701b10cef2046fbd86be49/action.yml) against the login `Jorge-Lana` using the built-in GitHub token. It validates the SVG, returns a SHA-256 digest and uploads only the SVG for one day.
2. A fresh job with `contents: write` downloads the artifact into the runner's temporary directory. The [verifier](https://github.com/Jorge-Lana/night-city/blob/38fe5a0fd1d690c52c701b10cef2046fbd86be49/verify/action.yml) checks its digest, expected login, SVG structure and animation contract before checkout. This checks the artifact transfer and format. The pinned generator remains trusted for calendar accuracy.
3. The job stages only `gitworld.svg` on `city-output`. An unchanged image creates no commit. No force push or branch reset is used. A failed run leaves the last published city visible.

## Change or verify

- Edit `theme` in the workflow to select `midnight`, `aurora` or `sunset`. When upgrading Night City, review the source and update both Action references to the same full commit SHA.
- Inspect both jobs in [Actions](https://github.com/Jorge-Lana/Jorge-Lana/actions/workflows/city.yml). Confirm **Validated Night City V3** in the verification log, then check the [profile](https://github.com/Jorge-Lana) and the [output history](https://github.com/Jorge-Lana/Jorge-Lana/commits/city-output/). Cached images can lag behind the published commit.
- For independent verification, run the following commands from a local checkout of the pinned Night City revision.

```bash
python3 -B -m unittest discover -s tests -v
curl --fail --location --output /tmp/jorge-night-city.svg \
  https://raw.githubusercontent.com/Jorge-Lana/Jorge-Lana/city-output/gitworld.svg
python3 -I night_city/validate.py /tmp/jorge-night-city.svg Jorge-Lana
```

## Rollback

For a theme or pin regression, restore the known-good values through a reviewed PR. For a full V2 rollback, revert the V3 profile integration PR so the earlier workflow, scripts and tests return together. Run the restored workflow on `main` and check the image before closing the incident. Keep both output histories intact.
