# Third-party notices

LUNA-OPS uses the components below. Names, versions and licences are copied from the metadata of the
installed packages (Python: `requirements.txt` and its dependencies; JavaScript: non-development packages in
`frontend/package-lock.json`, which are bundled into `frontend/dist`). Each component remains under its own licence;
the full texts ship with the packages. Development and test tools are not listed.

## JavaScript (bundled in the web interface)

| Package | Version | Licence |
|---|---|---|
| js-tokens | 4.0.0 | MIT |
| loose-envify | 1.4.0 | MIT |
| plotly.js-dist-min | 4.3.1 | MIT |
| react | 18.3.1 | MIT |
| react-dom | 18.3.1 | MIT |
| scheduler | 0.23.2 | MIT |
| three | 0.187.0 | MIT |

## Python (installed by `run.py`, not redistributed in this repository)

| Package | Version | Licence |
|---|---|---|
| annotated-doc | 0.0.6 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.16.0 | MIT |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) |
| charset-normalizer | 3.5.3 | MIT |
| click | 8.5.1 | BSD-3-Clause |
| exceptiongroup | 1.3.2 | MIT License |
| fastapi | 0.162.5 | MIT |
| h11 | 0.16.0 | MIT License |
| idna | 3.21 | BSD-3-Clause |
| jplephem | 2.24 | MIT |
| numpy | 2.2.6 | BSD License |
| opentelemetry-api | 1.46.1 | Apache-2.0 |
| pandas | 2.3.3 | BSD License |
| pydantic | 2.14.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| python-dateutil | 3.0.0 | BSD License, Apache Software License |
| pytz | 2026.6 | MIT License |
| requests | 2.34.2 | Apache Software License |
| scipy | 1.15.3 | BSD License |
| sgp4 | 2.27 | MIT |
| six | 1.17.0 | MIT License |
| skyfield | 1.55 | MIT License |
| starlette | 1.7.0 | BSD-3-Clause |
| tifffile | 2025.5.10 | BSD-3-Clause |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.6 | Apache-2.0 |
| urllib3 | 2.8.0 | MIT |
| uvicorn | 0.54.0 | BSD-3-Clause |

## Data and imagery

See `docs/data_sources.md` and the Data & Methods page for sources and credits.

## Licence texts for bundled JavaScript

### js-tokens

```
The MIT License (MIT)

Copyright (c) 2014, 2015, 2016, 2017, 2018 Simon Lydell

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

### loose-envify

```
The MIT License (MIT)

Copyright (c) 2015 Andres Suarez <zertosh@gmail.com>

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

### plotly.js-dist-min

```
MIT License

Copyright (c) 2016-2024 Plotly Technologies Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

### react

```
MIT License

Copyright (c) Facebook, Inc. and its affiliates.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### react-dom

```
MIT License

Copyright (c) Facebook, Inc. and its affiliates.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### scheduler

```
MIT License

Copyright (c) Facebook, Inc. and its affiliates.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### three

```
The MIT License

Copyright © 2010-2026 three.js authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

## Live Space Feed data sources

Fetched at run time by the local server, without API keys, cached in `data/live/feeds/`. Each panel links its source.

| Source | Use | Terms |
|---|---|---|
| [Launch Library 2](https://thespacedevs.com/llapi) (The Space Devs) | launches | Free API, anonymous use rate limited (about 15 requests/hour; this app uses at most 2/hour plus retries). Attribution appreciated. Not redistributed here. |
| [Spaceflight News API](https://spaceflightnewsapi.net/) | headlines, summaries, links | Free API. Article content belongs to the respective publishers. Not redistributed here. |
| [corquaid/international-space-station-APIs](https://github.com/corquaid/international-space-station-APIs) | people in space | Community-maintained, MIT licence; dated snapshot in `data/processed/feeds/people.json`. |
| [Where the ISS at?](https://wheretheiss.at/w/developer) | ISS position | Free API, about 1 request/second limit. Not redistributed here. |
| [NASA/JPL SSD Close Approach Data API](https://ssd-api.jpl.nasa.gov/doc/cad.html) | asteroid approaches | US government (NASA/JPL) data; snapshot in `data/processed/feeds/neo.json`. |
| [NOAA SWPC](https://www.swpc.noaa.gov/) | Kp, solar wind, magnetic field, X-ray flux | US government data, public domain; snapshot in `data/processed/feeds/solar.json`. |
| [NASA DSN Now](https://eyes.nasa.gov/dsn/dsn.html) | antenna activity | NASA data feed, not a documented API; snapshot in `data/processed/feeds/dsn.json`. |

Launch Library 2 and Spaceflight News API publish no licence permitting redistribution (checked 2026-12-11), so no offline copy of either is shipped.

## CelesTrak orbit data

The Earth orbit catalogue and SOCRATES conjunction reports come from [CelesTrak](https://celestrak.org/) (Dr. T.S. Kelso).
A dated snapshot is committed under `data/` so the app works offline; the app downloads newer data only as often as
CelesTrak's [usage policy](https://celestrak.org/usage-policy.php) allows. Credit CelesTrak if you reuse it.

No endorsement by any of these organisations is implied.

## Moon Atlas data and imagery

- `frontend/public/textures/moon_atlas_8k.jpg`: converted (JPEG re-encode) from `lroc_color_poles_8k.tif`, CGI Moon Kit,
  NASA's Scientific Visualization Studio, <https://svs.gsfc.nasa.gov/4720> (LRO LROC data; credit NASA/GSFC/Arizona State University).
  NASA imagery is generally not subject to copyright in the United States; credit is given as requested by NASA.
- `data/curated/moon_ephemeris.json.gz`: spacecraft vectors from the NASA/JPL Horizons API, <https://ssd.jpl.nasa.gov/horizons/>.
- `data/curated/moon_*.json`: facts compiled from NASA NSSDCA, NASA, ISRO and Wikipedia (CC BY-SA 4.0) pages;
  each record links its source. Summaries are written for this project.
