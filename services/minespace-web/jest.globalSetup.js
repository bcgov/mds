// Run tests in UTC so date formatting (and snapshots) match CI regardless of the developer's local timezone.
module.exports = async () => {
  process.env.TZ = "UTC";
};
