# django-metrika

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Django developers install a reusable library. Staff with permission to view statistics use Django Admin to compare response counts, find busy routes and inspect HTTP status codes.

## Product Purpose

Show how often Django serves selected responses without a client script or a per-visitor event log. Counts refer to responses, not people or sessions.

## Capabilities and Constraints

One read-only page in Django Admin combines the daily trend, route ranking and HTTP breakdown. A single filter form applies to every section. All reporting dates use UTC. The Python API and collection must work independently of admin, sessions and auth.
