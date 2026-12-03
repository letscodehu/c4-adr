<!--
  Home page of the Structurizr site (workspace-level documentation, `!docs home` in
  workspace.dsl). It must stay outside docs/architecture/decisions/, or adrmap would
  read it as an ADR.

  Links: the ADR site is linked with the relative path ../adr/. This page is served at
  /c4-adr/main/, and the adrmap site at /c4-adr/adr/, so ../adr/ works on GitHub Pages
  and in a local build of both sites into one folder (site generatr into build/site,
  adrmap into build/site/adr). The site generatr keeps relative Markdown links as they
  are (checked locally with site generatr 1.6.0, see PR for issue #41).
-->

# Webshop architecture

This site shows the [C4 model](https://c4model.com/) of an imaginary webshop. The model
is written in Structurizr DSL and evolves together with the Architecture Decision
Records (ADRs): every change to the diagrams comes with the decision that explains it.

## [Architecture decisions →](../adr/)

The ADR site shows every decision on a timeline with its status, has full-text search,
and links superseded decisions to the ones that replaced them.

## Views

- [System Context](webshop/context/): the webshop, its users and the systems around it.
- [Containers](webshop/container/): the applications and data stores it is made of.
- [Components](webshop/component/webshop-monolith/): the modules inside the monolith.
- [Deployment](webshop/deployment/): where the containers run.
- [Checkout](webshop/dynamic/): the checkout flow as a dynamic view.

## Source

The model, the ADRs and the CI that keeps them in step are on
[GitHub](https://github.com/letscodehu/c4-adr). The
[Walkthrough](https://github.com/letscodehu/c4-adr#walkthrough) tells the story one pull
request at a time.
