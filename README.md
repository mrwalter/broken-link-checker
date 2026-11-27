# broken-link-checker [![NPM Version][npm-image]][npm-url] ![Build Status][ci-image] [![Coverage Status][coveralls-image]][coveralls-url] [![Dependency Monitor][greenkeeper-image]][greenkeeper-url]

> Find broken links, missing images, etc within your HTML.

* ✅ **Complete**: Unicode, redirects, compression, basic authentication, absolute/relative/local URLs.
* ⚡️ **Fast**: Concurrent, streamed and cached.
* 🍰 **Easy**: Convenient defaults and very configurable.

Other features:
* Support for many HTML elements and attributes; not only `<a href>` and `<img src>`.
* Support for relative URLs with `<base href>`.
* WHATWG specifications-compliant [HTML](https://html.spec.whatwg.org) and [URL](https://url.spec.whatwg.org) parsing.
* Honor robot exclusions (robots.txt, headers and `rel`), optionally.
* Detailed information for reporting and maintenance.
* URL keyword filtering with simple wildcards.
* Pause/Resume at any time.


## Installation

[Node.js](https://nodejs.org) `>= 14` is required. There're two ways to use it:

### Command Line Usage
To install, type this at the command line:
```shell
npm install broken-link-checker -g
```
After that, check out the help for available options:
```shell
blc --help
```
A typical site-wide check might look like:
```shell
blc http://yoursite.com -ro
# or
blc path/to/index.html -ro
```

**Note:** HTTP proxies are not directly supported. If your network is configured incorrectly with no resolution in sight, you could try using a [container with proxy settings](https://docs.docker.com/network/proxy/).

### Docker

Build and run locally without publishing:

```shell
docker build --pull -t broken-link-checker:tls-fix .
docker run --rm broken-link-checker:tls-fix -o https://home.ttic.edu/~mwalter/
```

The image installs the published `broken-link-checker@0.7.8` CLI, including its
`bhttp` HTTP dependency. It does not compile this repository's development
0.8.x source or use its `got` dependency. The CLI entrypoint remains `blc`.

The image uses Node 24 and Debian's `ca-certificates` package.
`NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt` adds the OS trust store
to Node's bundled roots while preserving certificate and hostname verification.
The previous Ubuntu 20.04 image installed Node 10.19.0; its certificate trust
failed for `https://cs.uchicago.edu/` with `UNABLE_TO_GET_ISSUER_CERT_LOCALLY`.
The published checker's error table does not recognize that TLS code, so it
reports `BLC_UNKNOWN`. Other failures can also produce `BLC_UNKNOWN`.
Do not work around trust errors by disabling TLS verification.

Run the image regression test (requires network access):

```shell
docker run --rm --entrypoint node \
  -v "$PWD/scripts/test-image.cjs:/tmp/test-image.cjs:ro" \
  broken-link-checker:tls-fix /tmp/test-image.cjs
```

This tests native HTTPS and the installed checker against the Chicago CS and
TTIC sites, then verifies that both reject a local self-signed certificate.
Rebuild periodically with `--pull --no-cache` to refresh the runtime and OS CAs.
The existing `make build` target publishes a multi-architecture image; it is
not a local-only build. Jenkins must pull the updated registry image after it
is published to receive the fix.

#### Scheduled image updates

`.github/workflows/docker.yml` rebuilds every Monday at 09:23 UTC, on Docker-related
changes pushed to `main`, and supports
manual runs from **Actions → Rebuild Docker image → Run workflow**. It builds
both `linux/amd64` and `linux/arm64` with `--pull --no-cache`, tests TLS and CLI
startup on each, then publishes the exact tested images to Docker Hub. Both
`latest` and a unique date/commit/run tag identify the multi-platform release.
Failed builds or tests leave `latest` unchanged.

To enable publication, merge the workflow, Dockerfile, and smoke test onto the
default branch and configure **Settings → Secrets and variables → Actions**:

- Repository variable `DOCKERHUB_USERNAME`: `mrwalter` (or an authorized account).
- Repository secret `DOCKERHUB_TOKEN`: a Docker Hub access token with write access
  to `mrwalter/broken-link-checker`.

Run the workflow manually once to verify credentials and publication. Enable
GitHub Actions failure notifications for the account responsible for maintenance.
GitHub may delay scheduled jobs and disables schedules in public repositories
after 60 days without repository activity; monitor runs and re-enable the workflow
if necessary. See [GitHub's schedule documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

Have Jenkins fetch the newest tested release instead of reusing its cached image:

```shell
docker run --rm --pull=always mrwalter/broken-link-checker:latest \
  -o https://home.ttic.edu/~mwalter/
```

#### Scheduling from Jenkins

`deploy/jenkins/Jenkinsfile` provides a separate weekly release job. It calls
GitHub; Docker builds and Docker Hub credentials remain in GitHub Actions.
The Jenkins agent needs Git and access to Docker, as used by the link-check job.
The helper runs in `python:3.13-slim`; Python need not be installed in Jenkins.
The container needs HTTPS access to `api.github.com`, and Docker needs access
to Docker Hub. The script is passed over standard input, so no host workspace
mount is required. The GitHub token is passed through an environment variable.
Jenkins needs the Pipeline, Git, and Credentials Binding plugins.

1. Create a GitHub **fine-grained personal access token** owned by `mrwalter`.
   Select only `broken-link-checker` and grant repository **Actions: Read and
   write**. Choose an expiration date and arrange renewal before it expires.
2. In Jenkins, open **Manage Jenkins → Credentials**, select the appropriate
   credential store/domain, and add **Secret text**. Paste the token as the
   secret and use ID `github-blc-actions`. Do not put the token in the repository.
3. Create a new **Pipeline** job named `Rebuild broken-link-checker image`.
   Choose **Pipeline script from SCM → Git**, repository URL
   `https://github.com/mrwalter/broken-link-checker.git`, branch `*/main`, and
   script path `deploy/jenkins/Jenkinsfile`. Public checkout needs no credential;
   the pipeline binds the API token separately.
4. Save and click **Build Now** once. The initial run installs the weekly
   schedule: Monday during the 03:00 hour in `America/Chicago`. A successful job
   means the corresponding GitHub release completed successfully, not merely
   that the request was accepted. The console prints the exact GitHub run link.
5. After the first successful Jenkins run, remove the `schedule:` section from
   `.github/workflows/docker.yml` to avoid duplicate weekly builds. Keep `push`
   and `workflow_dispatch`. The GitHub schedule remains enabled during setup.

The script re-enables only `disabled_inactivity`, preserves manual disables,
and fails the Jenkins job if the release fails or takes more than 40 minutes.
If GitHub initially returns 404 for the newly dispatched run, the script retries
the status request for up to two minutes without dispatching another build.
An expired credential or API/network error also fails the job; configure Jenkins
failure notifications. A timeout does not cancel the remote GitHub run, so check
its status before retrying. Keep this job separate from the website link check.

Run the script's offline tests with
`python3 scripts/test-trigger-docker-release.py`.
API behavior follows [GitHub's workflow endpoints](https://docs.github.com/en/rest/actions/workflows).

### Programmatic API
To install, type this at the command line:
```shell
npm install broken-link-checker
```
The remainder of this document will assist you in using the API.


## Classes
While all classes have been exposed for custom use, the one that you need will most likely be [`SiteChecker`](#sitechecker).

### `HtmlChecker`
Scans an HTML document to find broken links. All methods from [`EventEmitter`](https://nodejs.org/api/events.html#events_class_eventemitter) are available.

```js
const {HtmlChecker} = require('broken-link-checker');

const htmlChecker = new HtmlChecker(options)
  .on('error', (error) => {})
  .on('html', (tree, robots) => {})
  .on('queue', () => {})
  .on('junk', (result) => {})
  .on('link', (result) => {})
  .on('complete', () => {});

htmlChecker.scan(html, baseURL);
```

#### Methods & Properties
* `.clearCache()` will remove any cached URL responses.
* `.isPaused` returns `true` if the internal link queue is paused and `false` if not.
* `.numActiveLinks` returns the number of links with active requests.
* `.numQueuedLinks` returns the number of links that currently have no active requests.
* `.pause()` will pause the internal link queue, but will not pause any active requests.
* `.resume()` will resume the internal link queue.
* `.scan(html, baseURL)` parses & scans a single HTML document and returns a `Promise`. Calling this function while a previous scan is in progress will result in a thrown error. Arguments:
  * `html` must be either a [`Stream`](https://nodejs.org/api/stream.html) or a string.
  * `baseURL` must be a [`URL`](https://mdn.io/URL). Without this value, links to relative URLs will be given a `BLC_INVALID` reason for being broken (unless an absolute `<base href>` is found).

#### Events
* `'complete'` is emitted after the last result or zero results.
* `'error'` is emitted when an error occurs within any of your event handlers and will prevent the current scan from failing. Arguments:
  * `error` is the `Error`.
* `'html'` is emitted after the HTML document has been fully parsed. Arguments:
  * `tree` is supplied by [parse5](https://npmjs.com/parse5).
  * `robots` is an instance of [robot-directives](https://npmjs.com/robot-directives) containing any `<meta>` robot exclusions.
* `'junk'` is emitted on each skipped/unchecked link, as configured in options. Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
* `'link'` is emitted with the result of each checked/unskipped link (broken or not). Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
* `'queue'` is emitted when a link is internally queued, dequeued or made active.


### `HtmlUrlChecker`
Scans the HTML content at each queued URL to find broken links. All methods from [`EventEmitter`](https://nodejs.org/api/events.html#events_class_eventemitter) are available.

```js
const {HtmlUrlChecker} = require('broken-link-checker');

const htmlUrlChecker = new HtmlUrlChecker(options)
  .on('error', (error) => {})
  .on('html', (tree, robots, response, pageURL, customData) => {})
  .on('queue', () => {})
  .on('junk', (result, customData) => {})
  .on('link', (result, customData) => {})
  .on('page', (error, pageURL, customData) => {})
  .on('end', () => {});

htmlUrlChecker.enqueue(pageURL, customData);
```

#### Methods & Properties
* `.clearCache()` will remove any cached URL responses.
* `.dequeue(id)` removes a page from the queue. Returns `true` on success or `false` on failure.
* `.enqueue(pageURL, customData)` adds a page to the queue. Queue items are auto-dequeued when their requests are complete. Returns a queue ID on success. Arguments:
  * `pageURL` must be a [`URL`](https://mdn.io/URL).
  * `customData` is optional data (of any type) that is stored in the queue item for the page.
* `.has(id)` returns `true` if the queue contains an active or queued page tagged with `id` and `false` if not.
* `.isPaused` returns `true` if the queue is paused and `false` if not.
* `.numActiveLinks` returns the number of links with active requests.
* `.numPages` returns the total number of pages in the queue.
* `.numQueuedLinks` returns the number of links that currently have no active requests.
* `.pause()` will pause the queue, but will not pause any active requests.
* `.resume()` will resume the queue.

#### Events
* `'end'` is emitted when the end of the queue has been reached.
* `'error'` is emitted when an error occurs within any of your event handlers and will prevent the current scan from failing. Arguments:
  * `error` is the `Error`.
* `'html'` is emitted after a page's HTML document has been fully parsed. Arguments:
  * `tree` is supplied by [parse5](https://npmjs.com/parse5).
  * `robots` is an instance of [robot-directives](https://npmjs.com/robot-directives) containing any `<meta>` and `X-Robots-Tag` robot exclusions.
  * `response` is the full HTTP response for the page, excluding the body.
  * `pageURL` is the `URL` to the current page being scanned.
  * `customData` is whatever was queued.
* `'junk'` is emitted on each skipped/unchecked link, as configured in options. Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
  * `customData` is whatever was queued.
* `'link'` is emitted with the result of each checked/unskipped link (broken or not) within the current page. Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
  * `customData` is whatever was queued.
* `'page'` is emitted after a page's last result, on zero results, or if the HTML could not be retrieved. Arguments:
  * `error` will be an `Error` if such occurred or `null` if not.
  * `pageURL` is the `URL` to the current page being scanned.
  * `customData` is whatever was queued.
* `'queue'` is emitted when a URL (link or page) is queued, dequeued or made active.


### `SiteChecker`
Recursively scans (crawls) the HTML content at each queued URL to find broken links. All methods from [`EventEmitter`](https://nodejs.org/api/events.html#events_class_eventemitter) are available.

```js
const {SiteChecker} = require('broken-link-checker');

const siteChecker = new SiteChecker(options)
  .on('error', (error) => {})
  .on('robots', (robots, customData) => {})
  .on('html', (tree, robots, response, pageURL, customData) => {})
  .on('queue', () => {})
  .on('junk', (result, customData) => {})
  .on('link', (result, customData) => {})
  .on('page', (error, pageURL, customData) => {})
  .on('site', (error, siteURL, customData) => {})
  .on('end', () => {});

siteChecker.enqueue(siteURL, customData);
```

#### Methods & Properties
* `.clearCache()` will remove any cached URL responses.
* `.dequeue(id)` removes a site from the queue. Returns `true` on success or `false` on failure.
* `.enqueue(siteURL, customData)` adds [the first page of] a site to the queue. Queue items are auto-dequeued when their requests are complete. Returns a queue ID on success. Arguments:
  * `siteURL` must be a [`URL`](https://mdn.io/URL).
  * `customData` is optional data (of any type) that is stored in the queue item for the site.
* `.has(id)` returns `true` if the queue contains an active or queued site tagged with `id` and `false` if not.
* `.isPaused` returns `true` if the queue is paused and `false` if not.
* `.numActiveLinks` returns the number of links with active requests.
* `.numPages` returns the total number of pages in the queue.
* `.numQueuedLinks` returns the number of links that currently have no active requests.
* `.numSites` returns the total number of sites in the queue.
* `.pause()` will pause the queue, but will not pause any active requests.
* `.resume()` will resume the queue.

#### Events
* `'end'` is emitted when the end of the queue has been reached.
* `'error'` is emitted when an error occurs within any of your event handlers and will prevent the current scan from failing. Arguments:
  * `error` is the `Error`.
* `'html'` is emitted after a page's HTML document has been fully parsed. Arguments:
  * `tree` is supplied by [parse5](https://npmjs.com/parse5).
  * `robots` is an instance of [robot-directives](https://npmjs.com/robot-directives) containing any `<meta>` and `X-Robots-Tag` robot exclusions.
  * `response` is the full HTTP response for the page, excluding the body.
  * `pageURL` is the `URL` to the current page being scanned.
  * `customData` is whatever was queued.
* `'junk'` is emitted on each skipped/unchecked link, as configured in options. Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
  * `customData` is whatever was queued.
* `'link'` is emitted with the result of each checked/unskipped link (broken or not) within the current page. Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
  * `customData` is whatever was queued.
* `'page'` is emitted after a page's last result, on zero results, or if the HTML could not be retrieved. Arguments:
  * `error` will be an `Error` if such occurred or `null` if not.
  * `pageURL` is the `URL` to the current page being scanned.
  * `customData` is whatever was queued.
* `'queue'` is emitted when a URL (link, page or site) is queued, dequeued or made active.
* `'robots'` is emitted after a site's robots.txt has been downloaded. Arguments:
  * `robots` is an instance of [robots-txt-guard](https://npmjs.com/robots-txt-guard).
  * `customData` is whatever was queued.
* `'site'` is emitted after a site's last result, on zero results, or if the *initial* HTML could not be retrieved. Arguments:
  * `error` will be an `Error` if such occurred or `null` if not.
  * `siteURL` is the `URL` to the current site being crawled.
  * `customData` is whatever was queued.

**Note:** the `filterLevel` option is used for determining which links are recursive.


### `UrlChecker`
Requests each queued URL to determine if they are broken. All methods from [`EventEmitter`](https://nodejs.org/api/events.html#events_class_eventemitter) are available.

```js
const {UrlChecker} = require('broken-link-checker');

const urlChecker = new UrlChecker(options)
  .on('error', (error) => {})
  .on('queue', () => {})
  .on('link', (result, customData) => {})
  .on('end', () => {});

urlChecker.enqueue(url, customData);
```

#### Methods & Properties
* `.clearCache()` will remove any cached URL responses.
* `.dequeue(id)` removes a URL from the queue. Returns `true` on success or `false` on failure.
* `.enqueue(url, customData)` adds a URL to the queue. Queue items are auto-dequeued when their requests are completed. Returns a queue ID on success. Arguments:
  * `url` must be a [`URL`](https://mdn.io/URL).
  * `customData` is optional data (of any type) that is stored in the queue item for the URL.
* `.has(id)` returns `true` if the queue contains an active or queued URL tagged with `id` and `false` if not.
* `.isPaused` returns `true` if the queue is paused and `false` if not.
* `.numActiveLinks` returns the number of links with active requests.
* `.numQueuedLinks` returns the number of links that currently have no active requests.
* `.pause()` will pause the queue, but will not pause any active requests.
* `.resume()` will resume the queue.

#### Events
* `'end'` is emitted when the end of the queue has been reached.
* `'error'` is emitted when an error occurs within any of your event handlers and will prevent the current scan from failing. Arguments:
  * `error` is the `Error`.
* `'junk'` is emitted for each skipped/unchecked result, as configured in options. Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
  * `customData` is whatever was queued.
* `'link'` is emitted for each checked/unskipped result (broken or not). Arguments:
  * `result` is a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js).
  * `customData` is whatever was queued.
* `'queue'` is emitted when a URL is queued, dequeued or made active.


## Options

### `cacheMaxAge`
Type: `Number`  
Default Value: `3_600_000` (1 hour)  
The number of milliseconds in which a cached response should be considered valid. This is only relevant if the `cacheResponses` option is enabled.

### `cacheResponses`
Type: `Boolean`  
Default Value: `true`  
URL request results will be cached when `true`. This will ensure that each unique URL will only be checked once.

### `excludedKeywords`
Type: `Array<String>`  
Default value: `[]`  
Will not check links that match the keywords and glob patterns within this list. The only wildcards supported are [`*` and `!`](https://npmjs.com/matcher).

This option does *not* apply to `UrlChecker`.

### `excludeExternalLinks`
Type: `Boolean`  
Default value: `false`  
Will not check external links (different protocol and/or host) when `true`; relative links with a remote `<base href>` included.

This option does *not* apply to `UrlChecker`.

### `excludeInternalLinks`
Type: `Boolean`  
Default value: `false`  
Will not check internal links (same protocol and host) when `true`.

This option does *not* apply to `UrlChecker` nor `SiteChecker`'s *crawler*.

### `excludeLinksToSamePage`
Type: `Boolean`  
Default value: `false`  
Will not check links to the same page; relative and absolute fragments/hashes included. This is only relevant if the `cacheResponses` option is disabled.

This option does *not* apply to `UrlChecker`.

### `filterLevel`
Type: `Number`  
Default value: `1`  
The tags and attributes that are considered links for checking, split into the following levels:
* `0`: clickable links
* `1`: clickable links, media, frames, meta refreshes
* `2`: clickable links, media, frames, meta refreshes, stylesheets, scripts, forms
* `3`: clickable links, media, frames, meta refreshes, stylesheets, scripts, forms, metadata

Recursive links have a slightly different filter subset. To see the exact breakdown of both, check out the [tag map](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/tags.js). `<base href>` is not listed because it is not a link, though it is always parsed.

This option does *not* apply to `UrlChecker`.

### `honorRobotExclusions`
Type: `Boolean`  
Default value: `true`  
Will not scan pages that search engine crawlers would not follow. Such will have been specified with any of the following:
* `<a rel="nofollow" href="…">`
* `<area rel="nofollow" href="…">`
* `<meta name="robots" content="noindex,nofollow,…">`
* `<meta name="googlebot" content="noindex,nofollow,…">`
* `<meta name="robots" content="unavailable_after: …">`
* `X-Robots-Tag: noindex,nofollow,…`
* `X-Robots-Tag: googlebot: noindex,nofollow,…`
* `X-Robots-Tag: otherbot: noindex,nofollow,…`
* `X-Robots-Tag: unavailable_after: …`
* robots.txt

This option does *not* apply to `UrlChecker`.

### `includedKeywords`
Type: `Array<String>`  
Default value: `[]`  
Will only check links that match the keywords and glob patterns within this list, _if any_. The only wildcard supported is `*`.

This option does *not* apply to `UrlChecker`.

### `includeLink`
Type: `Function`  
Default value: `link => true`  
A synchronous callback that is called after all other filters have been performed. Return `true` to include `link` (a [`Link`](https://github.com/stevenvachon/broken-link-checker/blob/master/lib/internal/Link.js)) in the list of links to be checked, or return `false` to have it skipped.

This option does *not* apply to `UrlChecker`.

### `includePage`
Type: `Function`  
Default value: `url => true`  
A synchronous callback that is called after all other filters have been performed. Return `true` to include `url` (a [`URL`](https://mdn.io/URL)) in the list of pages to be crawled, or return `false` to have it skipped.

This option does *not* apply to `UrlChecker` nor `HtmlUrlChecker`.

### `maxSockets`
Type: `Number`  
Default value: `Infinity`  
The maximum number of links to check at any given time.

### `maxSocketsPerHost`
Type: `Number`  
Default value: `2`  
The maximum number of links per host/port to check at any given time. This avoids overloading a single target host with too many concurrent requests. This will not limit concurrent requests to other hosts.

### `rateLimit`
Type: `Number`  
Default value: `0`  
The number of milliseconds to wait before each request.

### `requestMethod`
Type: `String`  
Default value: `'head'`  
The HTTP request method used in checking links. If you experience problems, try using `'get'`, however the `retryHeadFail` option should have you covered.

### `retryHeadCodes`
Type: `Array<Number>`  
Default value: `[405]`  
The list of HTTP status codes for the `retryHeadFail` option to reference.

### `retryHeadFail`
Type: `Boolean`  
Default value: `true`  
Some servers do not respond correctly to a `'head'` request method. When `true`, a link resulting in an HTTP status code listed within the `retryHeadCodes` option will be re-requested using a `'get'` method before deciding that it is broken. This is only relevant if the `requestMethod` option is set to `'head'`.

### `userAgent`
Type: `String`  
Default value: `'broken-link-checker/0.8.0 Node.js/14.16.0 (OS X; x64)'` (or similar)  
The HTTP user-agent to use when checking links as well as retrieving pages and robot exclusions.


## Handling Broken/Excluded Links
A broken link will have an `isBroken` value of `true` and a reason code defined in `brokenReason`. A link that was not checked (emitted as `'junk'`) will have a `wasExcluded` value of `true`, a reason code defined in `excludedReason` and a `isBroken` value of `null`.
```js
if (link.get('isBroken')) {
  console.log(link.get('brokenReason'));
  //-> HTTP_406
} else if (link.get('wasExcluded')) {
  console.log(link.get('excludedReason'));
  //-> BLC_ROBOTS
}
```

Additionally, more descriptive messages are available for each reason code:
```js
const {reasons} = require('broken-link-checker');

console.log(reasons.BLC_ROBOTS);       //-> Robots exclusion
console.log(reasons.ERRNO_ECONNRESET); //-> connection reset by peer (ECONNRESET)
console.log(reasons.HTTP_404);         //-> Not Found (404)

// List all
console.log(reasons);
```

Putting it all together:
```js
if (link.get('isBroken')) {
  console.log(reasons[link.get('brokenReason')]);
} else if (link.get('wasExcluded')) {
  console.log(reasons[link.get('excludedReason')]);
}
```

Finally, **it is important** to analyze links excluded with the `BLC_UNSUPPORTED` reason as it's possible for them to be broken.


## Roadmap Features
* `'info'` event with messaging such as 'Site does not support HTTP HEAD method' (regarding `retryHeadFail` option)
* add cheerio support by using parse5's htmlparser2 tree adaptor?
* load sitemap.xml at *start* of each `SiteChecker` site (since cache can expire) to possibly check pages that were not linked to, removing from list as *discovered* links are checked
* change order of checking to: tcp error, 4xx code (broken), 5xx code (undetermined), 200
* abort download of body when `options.retryHeadFail===true`
* option to retry broken links a number of times (default=0)
* option to scrape `response.body` for erroneous sounding text (using [fathom](https://npmjs.com/fathom-web)?), since an error page could be presented but still have code 200
* option to detect parked domain (302 with no redirect?)
* option to check broken link on archive.org for archived version (using [this lib](https://npmjs.com/archive.org))
* option to run `HtmlUrlChecker` checks on page load (using [jsdom](https://npmjs.com/jsdom)) to include links added with JavaScript?
* option to check if hashes exist in target URL document?
* option to parse Markdown in `HtmlChecker` for links
* option to check plain text URLs
* add throttle profiles (0–9, -1 for "custom") for easy configuring
* check [ftp:](https://npmjs.com/ftp), [sftp:](https://npmjs.com/ssh2) (for downloadable files)
* check ~~mailto:~~, news:, nntp:, telnet:?
* check that data URLs are valid (with [valid-data-url](https://www.npmjs.com/valid-data-url))?
* supply CORS error for file:// links on sites with a different protocol
* create an example with http://astexplorer.net
* use [debug](https://npmjs.com/debug)
* use [bunyan](https://npmjs.com/bunyan) with JSON output for CLI
* store request object/headers (or just auth) in `Link`?
* supply basic auth for "page" events?
* add option for `URLCache` normalization profiles


[npm-image]: https://img.shields.io/npm/v/broken-link-checker.svg
[npm-url]: https://npmjs.org/package/broken-link-checker
[ci-image]: https://img.shields.io/github/workflow/status/stevenvachon/broken-link-checker/tests
[coveralls-image]: https://img.shields.io/coveralls/stevenvachon/broken-link-checker.svg
[coveralls-url]: https://coveralls.io/github/stevenvachon/broken-link-checker
[greenkeeper-image]: https://badges.greenkeeper.io/stevenvachon/broken-link-checker.svg
[greenkeeper-url]: https://greenkeeper.io/
