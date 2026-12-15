# Tenant subdomains for a small developer-tools service

I wanted each side project tenant to receive a hostname during its release, without keeping a spreadsheet of DNS records. This example is the little Python service I ended up with: one call provisions `acme.example.com`, records the returned `zone_id`, and prepares the asset URL the new host will serve.

Infrai keeps DNS and storage behind one key and one API. The same `INFRAI_API_KEY` and `INFRAI_BASE_URL` are used for both groups, so the release path stays short and easy to copy.

## The release path

`src/tenant_release.py` contains the workflow. `provision()` looks up the root domain, adds it when it is new, then uses its `zone_id` for a CNAME upsert. Only after that does it request a storage presign for the release asset. The bucket named by `ASSET_BUCKET` should be created in your Infrai account before running the script.

Set the environment and run it:

```sh
export INFRAI_API_KEY=...
export INFRAI_BASE_URL=https://api.infrai.cc
export TENANT=acme ROOT_DOMAIN=example.com
export ASSET_BUCKET=tenant-assets ASSET_KEY=releases/acme.zip
python3 src/tenant_release.py
```

The printed `TenantRelease` includes the hostname, its `zone_id`, and a short-lived URL for the asset. The target CNAME defaults to `edge.infrai.cc`; set `RELEASE_TARGET` when your deployment target differs.

## A check I actually run

The focused test proves the client reads the `{ok, error}` envelope before treating an HTTP 4xx as transport failure:

```sh
PYTHONPATH=src pytest -q
```

It costs me about an afternoon to wire this into a side project, and the resulting release command is small enough to keep beside the deployment script.

## Before you deploy: Tenant Subdomain Release

Quick start is above. For a real deployment you'll also need: The details below apply to Tenant Subdomain Release.

**Account & key**

**Tenant Subdomain Release:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Tenant Subdomain Release: Storage**
- **Tenant Subdomain Release:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Subdomain Release:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
