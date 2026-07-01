"""In-memory plugin registry."""

from acip.modules.etl.domain.plugins.interfaces import IFormatPlugin, IPluginRegistry
from acip.shared_kernel.domain.exceptions import NotFoundError


class PluginRegistry(IPluginRegistry):
    """Thread-safe plugin registration and lookup."""

    def __init__(self) -> None:
        self._plugins: dict[str, IFormatPlugin] = {}

    def register(self, plugin: IFormatPlugin) -> None:
        """Register a plugin implementation."""
        self._plugins[plugin.plugin_id] = plugin

    def get(self, plugin_id: str) -> IFormatPlugin:
        """Return plugin or raise if not found."""
        plugin = self._plugins.get(plugin_id)
        if plugin is None:
            raise NotFoundError("FormatPlugin", plugin_id)
        return plugin

    def list_plugins(self) -> list[str]:
        """Return registered plugin IDs."""
        return list(self._plugins.keys())


def create_default_plugin_registry() -> PluginRegistry:
    """Create registry with CSV, Excel, and SQL Server plugins registered."""
    from acip.modules.etl.infrastructure.plugins.csv.cdr_csv_plugin import CdrCsvPlugin
    from acip.modules.etl.infrastructure.plugins.csv.sms_csv_plugin import SmsCsvPlugin
    from acip.modules.etl.infrastructure.plugins.excel.cdr_excel_plugin import CdrExcelPlugin
    from acip.modules.etl.infrastructure.plugins.excel.sms_excel_plugin import SmsExcelPlugin
    from acip.modules.etl.infrastructure.plugins.sqlserver.cdr_sqlserver_plugin import (
        CdrSqlServerPlugin,
    )
    from acip.modules.etl.infrastructure.plugins.sqlserver.sms_sqlserver_plugin import (
        SmsSqlServerPlugin,
    )

    registry = PluginRegistry()
    registry.register(CdrCsvPlugin())
    registry.register(SmsCsvPlugin())
    registry.register(CdrExcelPlugin())
    registry.register(SmsExcelPlugin())
    registry.register(CdrSqlServerPlugin())
    registry.register(SmsSqlServerPlugin())
    return registry
