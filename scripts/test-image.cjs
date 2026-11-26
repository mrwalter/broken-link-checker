"use strict";

// Run inside the image; see README.md for the docker invocation.
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const {mkdtempSync, readFileSync, rmSync} = require("node:fs");
const https = require("node:https");
const {tmpdir} = require("node:os");
const {join} = require("node:path");
const {UrlChecker} = require("/usr/local/lib/node_modules/broken-link-checker");

const deadline = setTimeout(() =>
{
	console.error("Image TLS tests timed out");
	process.exit(1);
}, 90000);

const get = url => new Promise((resolve, reject) =>
{
	const request = https.get(url, response =>
	{
		response.resume();
		resolve({authorized: response.socket.authorized, status: response.statusCode});
	});
	request.setTimeout(20000, () => request.destroy(new Error("HTTPS request timed out")));
	request.on("error", reject);
});

const check = url => new Promise(resolve =>
{
	const checker = new UrlChecker({cacheResponses: false}, {link: resolve});
	checker.enqueue(url);
});

const main = async () =>
{
	assert.notEqual(process.env.NODE_TLS_REJECT_UNAUTHORIZED, "0");
	for (const url of ["https://cs.uchicago.edu/", "https://home.ttic.edu/~mwalter/"])
	{
		const response = await get(url);
		assert.equal(response.authorized, true, url);
		assert.equal(response.status, 200, url);
		const result = await check(url);
		assert.equal(result.broken, false, `${url}: ${result.brokenReason}`);
		console.log(`PASS verified HTTPS and checker: ${url}`);
	}

	const directory = mkdtempSync(join(tmpdir(), "blc-tls-"));
	let server;
	try
	{
		const key = join(directory, "key.pem");
		const cert = join(directory, "cert.pem");
		execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes",
			"-keyout", key, "-out", cert, "-days", "1", "-subj", "/CN=localhost",
			"-addext", "subjectAltName=IP:127.0.0.1"], {stdio: "ignore"});
		server = https.createServer({key: readFileSync(key), cert: readFileSync(cert)},
			(request, response) => response.end("This certificate must not be trusted"));
		await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
		const url = `https://127.0.0.1:${server.address().port}/`;
		await assert.rejects(get(url), {code: "DEPTH_ZERO_SELF_SIGNED_CERT"});
		const result = await check(url);
		assert.equal(result.broken, true);
		assert.equal(result.http.response, null);
		console.log("PASS native HTTPS and checker reject an untrusted certificate");
	}
	finally
	{
		if (server) await new Promise(resolve => server.close(resolve));
		rmSync(directory, {recursive: true, force: true});
	}
};

main().catch(error =>
{
	console.error(error);
	process.exitCode = 1;
}).finally(() => clearTimeout(deadline));
