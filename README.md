# Example data for choicegraph

Ready-made data for the examples of [choicegraph](https://github.com/asiripanich/choicegraph), a simulation platform for travel demand
models. **The files are in the [releases](https://github.com/asiripanich/choicegraph-data/releases)**; this repository holds only what makes them.

```mermaid
flowchart LR
  P["Public files<br/>survey, timetable, map, census"] --> B["Built by the recipe<br/>of choicegraph"]
  B --> C["Tried:<br/>a run on the packed files"]
  C --> R["Release<br/>brisbane-2"]
  R --> U["Your computer"]
```

## Brisbane

South East Queensland: 2,121 zones, 1.5 million homes and 3.8 million people, made from open data.

| File | What is in it | Size |
| --- | --- | --- |
| `brisbane-run.tar.gz` | all that a run of the models reads: zones, homes, people, travel times | 287 MB |
| `brisbane-roads.tar.gz` | the roads with their traffic lights, the other traffic, and the transit lines, for runs that put cars on the roads and riders on the lines | 245 MB |
| `brisbane-survey.tar.gz` | the travel survey as tables, to estimate and calibrate the models on | 9 MB |
| `brisbane-small.tar.gz` | 327 suburbs and 5,000 homes, for the browser app | 9 MB |
| `brisbane-sources.tar` | the public files as they were, as some publishers replace theirs | 236 MB |
| `LICENCES.txt`, `sources.csv`, `SHA256SUMS` | whom to credit; where each public file comes from; the checksums | |

`brisbane-1-web` holds `brisbane-web.tar.gz`, the whole region cut down for the browser app: every zone, 20,000 homes, under 60 MB. The app reads it,
and `brisbane-small.tar.gz`, from <https://asiripanich.github.io/choicegraph-data/>, as a page in a browser can't read a release file.

A release never changes. New data get the next number, and each version of choicegraph names the number and the checksum that it was made with.

**To use it by hand**, unpack `brisbane-run.tar.gz` and `brisbane-roads.tar.gz` into `examples/brisbane/project/inputs/` of a clone of choicegraph,
and `brisbane-survey.tar.gz` into `examples/brisbane/`.

## Whose data these are

Not ours. The credits and the licence of each file are in [LICENCES.txt](brisbane/LICENCES.txt), and in every archive.

| From | Licence |
| --- | --- |
| South East Queensland Travel Survey, timetable and tickets: © State of Queensland (Department of Transport and Main Roads) | CC BY 4.0 |
| Census, areas and people: based on Australian Bureau of Statistics data; Queensland Government Statistician's Office | CC BY 4.0 |
| Jobs: © Brisbane City Council 2017 | CC BY 4.0 |
| Roads, paths, and the travel times made from them: © OpenStreetMap contributors, TomTom, through the Overture Maps Foundation | ODbL 1.0 |
| Shops, schools and other places: Overture Maps Foundation | CDLA Permissive 2.0, Apache 2.0, CC0 1.0 |

The data were changed, and most homes are made up from the survey and the census. Don't use them for a forecast or a decision.
The scripts of this repository are under the [BSD 3-Clause licence](LICENSE).

## Make a new release

1. In [`brisbane/release.yaml`](brisbane/release.yaml), raise `number`, and name the commit of choicegraph whose recipe to use.
2. Open a pull request. It builds the data, runs choicegraph on them, and keeps the files for a look.
3. Merge it. The same is done again, and the release is published with its checksums.

The file of the browser app has its own numbers, in [`web/release.yaml`](web/release.yaml), and [`web/site.txt`](web/site.txt) lists what the website serves.
