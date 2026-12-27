# Como contribuir com o REA-3D

Use `main` para a versão integrada. Comece cada mudança com uma branch curta a partir de uma cópia atualizada. Confira [instalação e atualização](README.md#atualizar) e preserve alterações locais.

```sh
git switch main
git pull --ff-only origin main
git switch -c feature/minha-melhoria
```

Use `feature/` para novos recursos, `fix/` para correções, `docs/` para documentação e `refactor/` para reorganização interna. Reserve `experimental/` para pesquisas com ciclo próprio.

## Antes de abrir o pull request

- Inclua um teste que demonstre o comportamento, as limitações e os casos de erro. Para o Vision, prefira cenas sintéticas reproduzíveis. Mantenha fotos particulares, relatórios, HTML e modelos locais fora do Git.
- Confira o diff preparado com `git diff --cached`. Registre mudanças visíveis no CHANGELOG e mantenha no README as instruções de instalação e atualização.
- Execute os comandos abaixo no ambiente virtual do projeto. Para o editor offline, faça também os [testes de navegador](README.md#testes).

```sh
python -m pip install -e ".[test,vision]"
python -m unittest discover -s tests -v
rea3d validate examples/nimbo-110/project.json
```

## Integração e versões

Abra o pull request para `main` com o objetivo, os testes e os limites conhecidos. Aguarde os três jobs de Tests em Python 3.10, 3.11 e 3.12 para o último commit. Use **Create a merge commit** para manter o histórico de cada mudança.

O [fluxo de limpeza](.github/workflows/cleanup.yml) só atua após merge em `main` no próprio repositório. Verifica se a ponta do PR pertence ao histórico integrado e se a branch ainda aponta para o mesmo commit. Preserva branches usadas por outros PRs abertos, forks, experimentos e nomes fora dos quatro prefixos. Com squash ou rebase pode ser necessária revisão manual. A automação não altera configurações administrativas.

Para uma versão publicada, confira o número em `pyproject.toml` e `src/rea3d/__init__.py`, o histórico de mudanças e os testes da `main`. Crie a tag `vX.Y.Z` nesse commit e publique as notas. Nunca mova uma tag já distribuída. O Master Prompt segue sua própria numeração.
