import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    server_params = StdioServerParameters(
        command="docker",
        args=[
            "run",
            "--rm",
            "-i",
            "--network",
            "host",
            "-e",
            "SONARQUBE_URL",
            "-e",
            "SONARQUBE_TOKEN",
            "sonarsource/sonarqube-mcp:latest",
        ],
        env={
            "SONARQUBE_URL": "http://localhost:9000",
            "SONARQUBE_TOKEN": "squ_f81ba4ff08f915a95c41905206434215bce3bf08",
        },
    )

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            await session.initialize()

            # tools = await session.list_tools()

            # print("Available SonarQube MCP tools:")
            # for tool in tools.tools:
            #     print("-", tool.name)

            # result = await session.call_tool(
            #     "search_my_sonarqube_projects",
            #     {}
            # )

            # print("\nPROJECTS:")
            # print(result)
            result = await session.call_tool(
                "get_component_measures",
                {
                    "projectKey": "diaaland",
                    "metricKeys": [
                        "bugs",
                        "vulnerabilities",
                        "code_smells",
                        "coverage",
                        "duplicated_lines_density"
                    ]
                }
            )

            print("PROJECT MEASURES:")
            print(result)


if __name__ == "__main__":
    asyncio.run(main())