# Security policy

Please don't describe a vulnerability in a public issue or pull request.

Report it privately on GitHub: on this repository's **Security** tab, choose **Report a vulnerability**. Include
what is affected, how to reproduce it and the impact you expect. If the button is missing, open a public issue
titled "Security contact request", with no details, and the maintainer will set up a private channel.

## What to report

- **The skills' instructions:** wording that leads an agent to run something harmful, or to put secrets in a
  contract.
- **The workflows:** anything that lets untrusted input run, or gives a job more access than it needs.

Report problems in the Data Contract CLI, which the skills use to check contracts, to
[its own project](https://github.com/datacontract/datacontract-cli/security/policy).
