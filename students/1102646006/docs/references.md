# References

The following resources are relevant to the implementation and its dataset/framework context.

1. Romero, and Suyama (2025). *Agentic AI for Intent-Based Industrial Automation*. arXiv:2506.04980. https://arxiv.org/abs/2506.04980
2. Original Talk to Your Factory project: https://github.com/RomeroCode/talk-to-your-factory
3. Google Agent Development Kit documentation: https://google.github.io/adk-docs/
4. Gemini API documentation: https://ai.google.dev/gemini-api/docs
5. NASA Prognostics Center of Excellence, C-MAPSS dataset information: https://www.nasa.gov/content/prognostics-center-of-excellence-data-set-repository
6. Saxena, A., Goebel, K., Simon, D., and Eklund, N. (2008). *Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation*. Proceedings of the International Conference on Prognostics and Health Management.
7. Python documentation: https://docs.python.org/3/
8. SQLite documentation: https://www.sqlite.org/docs.html

Dataset-specific usage in this project: the FD001 test data is used to retrieve the latest available sensor record, and the FD001 RUL file is used to retrieve an RUL value by engine index. The project does not train a new RUL model.
