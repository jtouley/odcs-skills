# Security policy

Please don't describe a vulnerability in a public issue or pull request.

Report it privately on GitHub: on this repository's **Security** tab, choose **Report a vulnerability**. Include
what is affected, how to reproduce it and the impact you expect. If the button is missing, open a public issue
titled "Security contact request", with no details, and the maintainer will set up a private channel.

## What to report

- **The validator:** a contract or schema file that makes it run code, write outside its cache folder, or
  download from anywhere but the ODCS repository.
- **The skills' instructions:** wording that leads an agent to run something harmful or to put secrets in a
  contract.
- **The workflow:** anything that lets untrusted input run with more access than it needs.
