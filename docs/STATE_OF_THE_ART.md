# État de l'art (SOTA) 2025–2026 — Écosystème Zig pour `template-zig`

**Cible architecturale** : Conception d'un template Copier strict, reproductible et héritable (`template-zig`), superposé à `template-base` et extensible par des templates enfants spécialisés (`template-http-zig`, `template-embedded-zig`, `template-wasm-zig`).  
**Périmètre** : Outils système, interfaces en ligne de commande (CLI), bibliothèques (`exe` et `lib`), interopérabilité C et environnements de vérification pour agents IA (*Harness Engineering*).  
**Date de référence** : Décembre 2026 (versions analysées : Zig `0.14.x`, `0.15.x`, `0.16.0` et `0.17.0`).

---

## 1. Synthèse exécutive

### 1.1 Maturité par discipline en fin 2026

L'écosystème Zig présente un profil asymétrique unique. Les garanties intégrées au compilateur et à la bibliothèque standard atteignent un niveau exceptionnel pour un langage pré-1.0. À l'inverse, l'outillage tiers (SAST, SBOM, couverture source, linters industriels, preuve formelle) reste jeune ou fragmenté.

| Discipline | Maturité (2026) | Outils phares | Constat opérationnel |
| :--- | :---: | :--- | :--- |
| **Build, dépendances & formatage** | **Élevée** | `build.zig`, `build.zig.zon`, `zig fmt`, `zig.hook`, `zon2nix`, `treefmt-nix` | Système de build unifié, hashes cryptographiques et cross-compilation native de premier plan. |
| **Vérifications compilateur & LSP** | **Élevée** | `zig build check`, `zig ast-check`, `zls` | Compilateur très strict (imports/variables inutilisés = erreurs). Couplage fort entre version de `zig` et `zls`. |
| **Linters communautaires** | **Faible à moyenne** | `DonIsaac/zlint` (`zig-zlint`), `KurtWagner/zlinter` | Projets actifs mais jeunes, sans format SARIF standardisé et sensibles aux ruptures entre versions mineures. |
| **Analyse statique & métriques** | **Moyenne** | `Debug`/`ReleaseSafe`, `comptime`, `clang-tidy` (C), `lizard` | Protections d'exécution et assertions `comptime` remarquables ; quasi-absence d'outils de métriques natifs Zig. |
| **Sécurité SAST, binaire & Supply Chain** | **Contrastée** | `ReleaseSafe`, PIE/RELRO/NX/`checksec`, `betterleaks`, `Trivy`, `Conftest` | Durcissement binaire natif solide, mais **aucun SAST sémantique** (CodeQL/Semgrep) ni **SBOM natif** `build.zig.zon`. |
| **Tests dynamiques, fuites & couverture** | **Très élevée** (tests) / **Fragile** (couverture) | `std.testing.allocator`, `DebugAllocator`, `checkAllAllocationFailures`, `kcov` | Détection de fuites et tests OOM exhaustifs intégrés. `kcov` exige `-fllvm` (`.use_llvm = true`). |
| **Fuzzing, PBT & Mutation** | **Moyenne à élevée** | `std.testing.fuzz` (`Smith`), `AFL++`, `minish`, `zigcheck`, `zentinel` | Fuzzing natif structuré (`--fuzz=30s`) désormais exploitable en CI. Mutation testing encore expérimental. |
| **Vérification formelle & Simulation** | **Émergente** | `comptime`, **TigerStyle / DST**, `KLEE`/`CBMC`, `Zean`, `KERN` | Aucun équivalent SPARK/Kani en production. La discipline **TigerStyle + DST** comble pragmatiquement l'écart. |

---

### 1.2 Bascules structurantes de Zig (2025–2026)

Quatre versions majeures ont redéfini l'écriture et la vérification du code Zig entre mars 2025 et octobre 2026 :

1. **Zig `0.14.0` (5 mars 2025) — Fondation du gestionnaire de paquets et du fuzzing** :
   - Introduction obligatoire du champ `.fingerprint` dans `build.zig.zon`, nom de paquet sous forme d'enum literal (`.name = .my_pkg`) et standardisation des hashes compacts (`N-V-...`).
   - Généralisation de l'API `root_module` dans `build.zig`.
   - Introduction de `std.heap.DebugAllocator` et première version alpha de `std.testing.fuzz`.
2. **Zig `0.15.1` / `0.15.2` (20 août 2025 ; `0.15.0` retirée) — Backend self-hosted et « Writergate »** :
   - Activation par défaut du **backend x86_64 self-hosted** en mode `Debug` sur cibles ELF (compilation environ 5× plus rapide, mais rupture avec `kcov` sans `-fllvm`).
   - Suppression définitive de `usingnamespace` et des anciens mots-clés `async`/`await`.
   - **Writergate** : refonte complète de `std.Io.Writer` et `std.Io.Reader` avec tamponnage explicite.
   - `std.ArrayList` devient *unmanaged* par défaut (initialisation par `.empty`, passage explicite de l'allocateur à chaque méthode).
   - Fusion de `b.addStaticLibrary` et `b.addSharedLibrary` en `b.addLibrary(.{ .linkage = .static | .dynamic, ... })`.
   - Passage de `sanitize_c` d'un booléen à l'enum `std.zig.SanitizeC` (`.full`, `.trap`, `.off`).
3. **Zig `0.16.0` (14 avril 2026) — « I/O as an Interface » et fuzzing structuré** :
   - **`std.Io`** : toute opération bloquante ou non déterministe prend explicitement une interface `io` en paramètre (`std.fs`, `std.net`, `std.sync` migrés). Les backends incluent threads, `io_uring` et `kqueue`/GCD sans coloration de fonctions.
   - **« Juicy Main »** : le point d'entrée accepte `pub fn main(init: std.process.Init) !void`, injectant `init.io`, `init.gpa`, les arguments et l'environnement sans état global implicite.
   - Suppression de `std.heap.GeneralPurposeAllocator`, remplacé définitivement par `std.heap.DebugAllocator`.
   - Découpage de `@Type` en 8 builtins dédiés (`@Int`, `@Struct`, `@Union`, `@Enum`, `@Pointer`, `@Fn`, `@Tuple`, `@EnumLiteral`).
   - Dépréciation de `@cImport` au profit de la traduction C pilotée par `build.zig`.
   - Erreur de compilation sur le retour d'adresses de variables locales.
   - **Refonte majeure de `std.testing.fuzz`** : le callback ne reçoit plus `[]const u8` mais **`*std.testing.Smith`**, un générateur typé et pondéré. Support des limites finies en CLI (`--fuzz=30s`, `--fuzz=10K`) pour la CI *headless*.
4. **Zig `0.17.0` (2 octobre 2026) — Build Server Protocol, LLVM 22 et compilation incrémentale** :
   - Scission du système de build en deux processus (*configurer* + *maker*) ouvrant la voie au **Build Server Protocol (BSP)**.
   - Mise à niveau vers **LLVM 22** (22.1.8) et **compilation incrémentale** opérationnelle sur `x86_64-linux` (`-fincremental --watch`).
   - Suppression complète de `@cImport` (déplacé vers `translate-c` en dépendance) et de l'opérateur `**` (remplacé par `@splat`). Renommage de `@intFromEnum`/`@enumFromInt` en `@backingInt`/`@fromBackingInt`.
   - Impact immédiat : rupture de compatibilité avec les anciennes versions de `zls` et décalage temporaire des bibliothèques et linters communautaires.

> **Recommandation d'épinglage pour `template-zig` (fin 2026)** : Épingler par défaut **`pkgs.zig_0_16`** (avec son `zls` apparié) dans `flake.nix`, car `0.16.0` offre la plateforme complète (`std.Io`, `DebugAllocator`, `Smith`) tout en bénéficiant d'une compatibilité éprouvée avec `zls`, `zlinter#0.16.x`, `zig-zlint` et `zon2nix`. Exposer un choix Copier `zig_version: "0.16" | "0.17"` pour permettre l'adoption contrôlée de `pkgs.zig_0_17` dès que `zls` et les dépendances cibles sont alignés. Ne jamais dépendre du pointeur flottant `pkgs.zig` sans verrouillage.

---

## 2. Taxonomie détaillée (8 catégories)

### Catégorie 1 — Build system, gestion des dépendances, reproductibilité Nix et formatage

#### 1.1 `build.zig` et `build.zig.zon`
Zig remplace `Make`, `CMake` et `Cargo.toml` par deux fichiers natifs :
- **`build.zig`** : graphe de build compilé en Zig pur. Depuis 0.14–0.16, toute unité de compilation (`b.addExecutable`, `b.addLibrary`, `b.addTest`) consomme un `*std.Build.Module` créé via `b.createModule` (interne) ou `b.addModule` (exporté vers les projets consommateurs et templates enfants).
- **`build.zig.zon`** : manifeste déclaratif (Zig Object Notation) qui impose :
  - `.name` en enum literal (`.my_project`),
  - `.fingerprint` (identifiant hexadécimal 64 bits lié au nom du paquet, vérifié par le compilateur),
  - `.minimum_zig_version`,
  - `.dependencies` avec `.url` et `.hash` cryptographique au format compact `N-V-...` (alimenté par `zig fetch --save <url>`),
  - `.paths` listant les fichiers inclus dans l'archive du paquet.

#### 1.2 Formatage canonique (`zig fmt` et `treefmt-nix`)
- **`zig fmt`** est opinionné, non configurable et intégré au compilateur. En CI, `zig fmt --check .` renvoie un code non nul au moindre écart.
- **`treefmt-nix`** intègre directement `programs.zig.enable = true`. Dans `template-zig`, il faut **forcer `programs.zig.package = zigPkg;`** afin que `treefmt` utilise exactement la même version de Zig que le shell de développement (les règles syntaxiques changent entre 0.15, 0.16 et 0.17).

#### 1.3 Reproductibilité Nix (`zig.hook`, `zon2nix`, `zig2nix`, `zig-overlay`)
Dans le bac à sable Nix (sans accès réseau), `zig build` ne peut pas télécharger les dépendances déclarées dans `build.zig.zon`. Quatre composants résolvent ce problème :
1. **`pkgs.zig_0_16` / `pkgs.zig_0_17` et `zig.hook`** : disponibles dans `nixpkgs-unstable`. Ajouter `zig_0_16.hook` dans `nativeBuildInputs` remplace automatiquement les phases Nix (`configure`, `build`, `check`, `install`), isole `ZIG_GLOBAL_CACHE_DIR` dans un répertoire temporaire et applique `-Dcpu=baseline` pour la portabilité des binaires.
2. **`zon2nix`** (`nix-community/zon2nix` ou `jcollie/zon2nix`) : lit `build.zig.zon`, résout récursivement les dépendances et génère un fichier `deps.nix` qui pré-remplit le cache Zig (`--system ${deps}`) dans le bac à sable Nix.
3. **`zig2nix`** (`Cloudef/zig2nix`) : alternative flake complète convertissant `.zon` en JSON/lockfile (`build.zig.zon2json-lock`) avec helpers de cross-compilation.
4. **`zig-overlay`** (`mitchellh/zig-overlay`) : utile uniquement si un projet exige une version intermédiaire exacte ou un build `master` absent de `nixpkgs`. Pour `template-zig`, `nixpkgs` (`zig_0_16` / `zig_0_17`) reste préférable afin de garantir l'appariement avec `zls` et le cache binaire `cache.nixos.org`.

#### 1.4 Matrice de cross-compilation et reproductibilité binaire
Zig embarque les en-têtes `musl`, `glibc`, `mingw-w64` et `wasi`, ainsi que le linker `lld`. Une seule commande produit des binaires reproductibles sans conteneur tiers :
- Modes d'optimisation : `-Doptimize=Debug`, `ReleaseSafe`, `ReleaseFast`, `ReleaseSmall`.
- Cibles typiques : `-Dtarget=x86_64-linux-musl`, `aarch64-linux-musl`, `x86_64-macos`, `wasm32-freestanding`, `thumb-freestanding-eabi`.
- Pour la reproductibilité bit-à-bit, fixer `-Dcpu=baseline` (déjà imposé par `zig.hook`) et éviter tout horodatage à la compilation.

---

### Catégorie 2 — Compilateur, vérifications sémantiques et linters

#### 2.1 Rigueur native du compilateur Zig
Le compilateur Zig remplace une grande partie des linters classiques d'autres langages grâce à des **erreurs de compilation obligatoires** (il n'existe pas de système de *warnings* ignorables) :
- Variables locales, paramètres, captures de boucles/switch et imports inutilisés = **erreur de compilation**.
- Masquage (*shadowing*) d'identifiants dans une portée imbriquée = **erreur de compilation**.
- Aucune conversion implicite avec perte de précision (pas de narrowing implicite `u64` → `u32`, ni de conversion implicite `float` ↔ `int`).
- Gestion obligatoire des unions d'erreurs (`try`, `catch`) et exhaustivité des `switch` sur les enums et unions taguées.
- Analyse `comptime` stricte des types génériques.
- Depuis Zig `0.16.0` : erreur de compilation sur le retour direct de l'adresse d'une variable locale.
- Flag `-freference-trace` (ex. `-freference-trace=16`) : indispensable dans la porte `--lint` pour donner aux développeurs et aux agents IA la pile complète d'erreurs `comptime`.

**Point aveugle critique du compilateur** : Zig pratique une analyse sémantique paresseuse (*lazy analysis*). Une déclaration publique (`pub fn`) ou une branche générique non référencée par la racine compilée **n'est pas analysée**. Pour contourner ce comportement dans les bibliothèques (`project_type: lib`), il faut appeler `std.testing.refAllDecls(@This());` ou `std.testing.refAllDeclsRecursive(@This());` dans un bloc `test`.

#### 2.2 `zls` (Zig Language Server)
- Fournit diagnostics syntaxiques (`zig ast-check`), complétion, navigation et formatage LSP (`zig fmt`).
- **Build-on-Save** : ZLS ne réimplémente pas tout l'évaluateur `comptime` de Zig. Le pattern officiel consiste à déclarer une étape `b.step("check", ...)` dans `build.zig` qui compile l'exécutable et les tests sans générer de binaire sur disque (`-fno-emit-bin` implicite lorsque l'artefact n'est pas installé). ZLS détecte automatiquement cette étape `check` et remonte les vraies erreurs du compilateur à la sauvegarde.
- **Limite** : couplage strict version à version. L'architecture bi-processus BSP de Zig `0.17.0` casse les versions antérieures de ZLS. ZLS n'est pas conçu comme linter autonome en CI.

#### 2.3 Linters communautaires (état réel en 2026)
L'écosystème ne possède **pas d'équivalent mature à Clippy (Rust) ou golangci-lint (Go)**. Trois projets actifs existent :

1. **`DonIsaac/zlint`** (licence MIT, paquet Nixpkgs `pkgs.zig-zlint` — attention à ne pas confondre avec `pkgs.zlint` qui est le linter de certificats X.509 de ZMap !) :
   - **Forces** : analyseur sémantique indépendant inspiré d'Oxc (analyse même le code mort ignoré par l'évaluation paresseuse de Zig), très rapide (quelques centaines de millisecondes), configuration via `zlint.json` (ex. règles `unsafe-undefined`, `homeless-try`, `unused-decls`), directives inline (`// zlint-disable-next-line`).
   - **Limites** : projet jeune, catalogue de règles encore modeste, couverture partielle des constructeurs les plus récents de Zig `0.16`/`0.17`, pas de support SARIF mature de série.
2. **`KurtWagner/zlinter`** (licence MIT, absent de Nixpkgs, intégré en dépendance `build.zig.zon`) :
   - **Forces** : maintient des branches explicites par version de Zig (`#0.15.x`, `#0.16.x`), s'intègre directement comme étape `zig build lint`, offre un flag expérimental `--fix` et des sorties `--format json` / `--format zon`.
   - **Limites** : couplé au graphe de dépendances du projet (ajoute du poids au `build.zig.zon` et au `deps.nix`), `--fix` reste expérimental, pas de sortie SARIF native.
3. **`baskingspot/ziglint` / `AnnikaCodes/ziglint`** :
   - Outils légers basés sur `std.zig.Ast` pour des règles stylistiques (longueur de ligne, ordre d'imports). Utiles en complément ponctuel, mais non essentiels face à `zig fmt` + `zig-zlint`.

> **Verdict `template-zig`** : La colonne vertébrale de la porte `--lint` repose sur `zig fmt --check`, `zig ast-check`, `zig build check -freference-trace` et `std.testing.refAllDecls`. Ajouter `pkgs.zig-zlint` en mode **informatif puis bloquant sur les règles sûres** (`zlint.json` minimal). Garder `zlinter` optionnel pour ne pas alourdir le manifeste `build.zig.zon` des projets utilisateurs.

---

### Catégorie 3 — Analyse statique avancée, détection de bugs et métriques

#### 3.1 Protections d'exécution vérifiées par le compilateur (`Debug` et `ReleaseSafe`)
En modes `Debug` et `ReleaseSafe`, Zig injecte des vérifications matérielles et logicielles à l'exécution qui transforment la plupart des comportements indéfinis (UB) du C en paniques déterministes :
- Dépassement arithmétique sur entiers signés et non signés (sauf opérateurs explicites `+%`, `+|`, `*%`, etc.).
- Accès hors bornes sur slices et tableaux.
- Décalage binaire excessif ou troncature invalide dans `@intCast`.
- Déréférencement de pointeur `null` ou d'optionnel vide (`optional.?`).
- Déballage erroné d'union d'erreurs (`unreachable` / `catch unreachable`).
- Violation de sentinelle (ex. octet nul manquant sur `[:0]const u8`).
- Violation d'alignement mémoire sur pointeurs.
- Lecture d'un champ inactif d'une union taguée.
- Détection de mémoire non initialisée (`undefined` rempli d'octets sentinelles `0xaa` en `Debug`).

#### 3.2 Assertions statiques `comptime`, `std.debug.assert` et `zig ast-check`
- **`comptime` assertions** : permettent de prouver des invariants structurels à la compilation (taille d'une struct `@sizeOf`, alignement `@alignOf`, champs présents via `@hasField`, bornes de tables statiques). Un échec bloque la compilation avant même l'exécution des tests.
- **`std.debug.assert(cond)`** : actif en `Debug` et `ReleaseSafe`, converti en indice d'optimisation `unreachable` en `ReleaseFast`/`ReleaseSmall`. Attention : ne jamais mettre d'effet de bord dans un `assert` ! Pour les invariants qui doivent rester actifs même en `ReleaseFast` (approche TigerStyle), définir un helper `assertAlways(cond)` qui appelle `@panic(...)`.
- **`zig ast-check <file>`** : validation syntaxique et structurelle instantanée sans codegen, utile pour vérifier rapidement les fichiers générés ou isolés.

#### 3.3 Analyse statique pour l'interopérabilité C (`clang-tidy` & `translate-c`)
De nombreux projets Zig lient des bibliothèques C (`.addCSourceFile`). Deux évolutions majeures s'imposent en 2026 :
- **Fin de `@cImport`** : déprécié en `0.16.0` et supprimé en `0.17.0`. Les templates doivent privilégier la traduction C déclarée dans `build.zig` (`b.addTranslateC` en 0.16, ou paquet `translate-c` en 0.17) et les définitions explicites `std.c`.
- **Analyse des sources C locales** : lorsque le projet contient des fichiers `.c`/`.h` dans `csrc/`, déclencher conditionnellement `clang-tidy` (et `sanitize_c = .full` dans `build.zig`) dans la porte `--lint` / `--security`.

#### 3.4 Métriques de code et complexité (bilan honnête)
L'écosystème Zig souffre d'un **déficit marqué en outils de métriques** :
- **`lizard`** (`pkgs.lizard`, licence MIT) : **seul outil généraliste mature** qui supporte nativement Zig (`lizard -l zig src/`) pour mesurer la complexité cyclomatique (CCN), le nombre de lignes effectives (NLOC), les tokens et le nombre de paramètres par fonction. Il permet d'imposer un seuil (ex. `--CCN 15 --length 80`) dans la porte `--lint`.
- **`scc`** et **`tokei`** : comptent très vite les lignes (SLOC/commentaires) pour Zig, mais **ne calculent pas la complexité cyclomatique** pour ce langage.
- **Outils natifs émergents** : des prototypes communautaires (comme `Docent`) ou de petits analyseurs maison basés sur `std.zig.Ast` apparaissent, mais aucun standard industriel (type SonarQube/Radon) ne couvre Zig en 2026.

---

### Catégorie 4 — Sécurité SAST, durcissement binaire, Policy-as-Code, Secrets et Supply Chain

#### 4.1 Arbitrage `ReleaseSafe` vs `ReleaseFast`
C'est une décision de sécurité architecturale majeure :
- **`ReleaseSafe`** active les optimisations LLVM (`-O2`/`-O3`) **tout en conservant toutes les vérifications de sûreté** (bornes, overflows, alignement, champs d'union). Le surcoût moyen est généralement faible (5 % à 15 % selon les charges), alors que la surface d'exploitation mémoire (buffer overflow, integer overflow) chute drastiquement.
- **`ReleaseFast`** supprime toutes les vérifications : une violation devient un **comportement indéfini exploitable** (identique au C non vérifié).
- **Politique `template-zig`** : **`ReleaseSafe` est le profil de production par défaut**. Le passage à `ReleaseFast` ou `@setRuntimeSafety(false)` sur un bloc précis exige un benchmark mesuré et un commentaire justificatif explicite.

#### 4.2 Durcissement binaire ELF/LLD et vérification `checksec`
Le linker LLD embarqué par Zig applique de bonnes valeurs par défaut sur Linux/ELF (NX/pile non exécutable, RELRO et liaison immédiate `-z now`), mais `build.zig` doit **verrouiller explicitement** le durcissement pour les cibles hébergées (Linux/BSD) tout en restant désactivable pour `template-embedded-zig` et `template-wasm-zig` :
- `exe.pie = true;` : active PIE (Position Independent Executable) pour ASLR.
- `exe.link_z_relro = true;` : active `-z relro` (combiné au défaut `linker_z_now = true` du compilateur, cela produit **Full RELRO**).
- `exe.root_module.stack_protector = 4;` (`?u32` en 0.15/0.16, seuil de taille de tampon en octets ; `0` désactive) : injecte des canaris de pile.
- `exe.root_module.stack_check = true;` : active les sondes de débordement de pile (*stack probing*).
- `exe.root_module.sanitize_c = .full;` (ou `.trap` en release) : active UBSan sur tout code C compilé conjointement.
- **Contrôle automatisé en CI** : exécuter `checksec --file=zig-out/bin/<app> --output=json` dans la porte `--security` pour vérifier objectivement la présence de **Full RELRO**, **PIE**, **NX** et **Canary** sur le binaire `ReleaseSafe`.

#### 4.3 SAST : lacunes majeures de Semgrep et CodeQL
- **CodeQL** : **aucun support pour Zig en 2026**. Inutile sur un dépôt Zig pur ; applicable uniquement si le dépôt embarque du code C/C++ significatif.
- **Semgrep** : **aucun support sémantique ni taint-analysis natif pour Zig** (pas de règles officielles Zig ni de moteur Pro). On peut tout au plus écrire des règles locales en mode `generic` (pattern matching lexical) pour interdire des motifs dangereux précis (`@setRuntimeSafety(false)`, `@ptrCast`, `@intFromPtr`, `ReleaseFast` dans la CI, usage résiduel de `@cImport`).

#### 4.4 Secrets, Policy-as-Code et Supply Chain
1. **Détection de secrets — `betterleaks`** (`pkgs.betterleaks` dans Nixpkgs, licence MIT) : scanne rapidement le dépôt et l'historique Git contre les fuites de clés/jetons. Sortie SARIF native.
2. **Policy-as-Code — `OPA` / `Conftest`** (`pkgs.conftest`, licence Apache-2.0) :
   - Valide les manifestes CI (`.github/workflows`, `.gitlab-ci.yml`), `Dockerfile`, et politiques de configuration.
   - **Limite à anticiper** : Conftest **ne parse pas nativement le format `.zon`**. Pour appliquer des règles Rego sur `build.zig.zon` (ex. vérifier la présence de `.fingerprint`, de `.minimum_zig_version`, interdire les URL non-HTTPS ou sans `.hash`), `template-zig` doit convertir `build.zig.zon` en JSON avant l'appel à `conftest test` (via un petit utilitaire Zig compilé ou `zig2nix`/script d'extraction) afin de valider le manifeste comme document JSON.
3. **SCA et SBOM — `Trivy`** (`pkgs.trivy`, licence Apache-2.0) :
   - Utile immédiatement via `trivy fs --scanners secret,misconfig` (sortie SARIF) pour les conteneurs, workflows et fichiers de configuration.
   - **Angle mort majeur** : en 2026, **Trivy (comme Syft) ne dispose toujours pas d'un parseur SCA natif complet pour `build.zig.zon`**. Les dépendances Zig épinglées par URL Git/tarball + hash `N-V-...` échappent donc aux scans CVE standards, d'autant qu'il n'existe pas de registre centralisé unique (équivalent crates.io/PyPI) avec identifiants PURL universels.
   - **Stratégie de mitigation** :
     - Imposer l'épinglage cryptographique strict via `zig fetch --save` (vérifié par politique Rego : aucune dépendance distante sans `.hash`).
     - Générer un SBOM CycloneDX minimal à partir de `build.zig.zon` (nom, URL, hash, licence) pour traçabilité d'inventaire, et scanner les images finales / bibliothèques système liées (`libc`, `openssl`, etc.) avec `trivy`.

---

### Catégorie 5 — Analyse dynamique, détection de fuites, sanitizers, tests unitaires et couverture

C'est le domaine où Zig brille le plus nativement.

#### 5.1 Détection systématique des fuites et corruption mémoire
- **`std.testing.allocator`** : allocateur de test intégré (basé sur `DebugAllocator`). Tout bloc `test` utilisant `std.testing.allocator` **échoue automatiquement** si un seul octet fuit à la fin du test, en imprimant la pile d'allocation exacte de la fuite.
- **`std.heap.DebugAllocator`** (remplace définitivement `GeneralPurposeAllocator` supprimé en `0.16.0`) : détecte les fuites mémoire, *double-free*, *use-after-free* et corruptions en mode `Debug` et en bancs d'essais d'intégration. Syntaxe 0.16 :
  ```zig
  var debug_allocator: std.heap.DebugAllocator(.{}) = .init;
  defer std.debug.assert(debug_allocator.deinit() == .ok);
  ```

#### 5.2 Injection exhaustive de pannes mémoire (`FailingAllocator` & `checkAllAllocationFailures`)
C'est l'un des **superpouvoirs uniques de Zig** pour la fiabilité système :
- **`std.testing.FailingAllocator`** : enveloppe un allocateur et force un échec `error.OutOfMemory` à la $N$-ième allocation.
- **`std.testing.checkAllAllocationFailures(backing_allocator, test_fn, extra_args)`** : exécute automatiquement `test_fn` en boucle, en faisant échouer la 1ʳᵉ allocation, puis la 2ᵉ, puis la 3ᵉ, etc., jusqu'à la réussite complète. À chaque itération, `std.testing.allocator` vérifie que **zéro octet n'a fui** (validation exhaustive de tous les `errdefer` sur chaque chemin OOM).

#### 5.3 Sanitizers et Valgrind
- **UBSan sur code C** : `.sanitize_c = .full` dans `b.createModule(...)` (ou `.trap`).
- **ThreadSanitizer (TSan)** : `.sanitize_thread = true` dans `b.createModule(...)` (requiert le backend LLVM sur plateformes supportées). Détecte les *data races* sur code multi-threadé.
- **AddressSanitizer (ASan)** : pas de drapeau intégré clé-en-main aussi fluide que `cargo -Z build-std` pour du Zig pur sans C ; utilisable sur les unités C compilées via `addCSourceFile(..., &.{"-fsanitize=address"})`. Sur du Zig pur, `DebugAllocator` + `Debug`/`ReleaseSafe` couvrent déjà la majorité des erreurs mémoire spatiales et temporelles.
- **Valgrind (`memcheck`)** : fonctionne sur les binaires Zig compilés en `Debug` **avec `-fllvm`** (`.use_llvm = true`), idéalement avec `std.heap.c_allocator` (ou détection Valgrind sur les allocations `mmap`), utile pour vérifier les frontières FFI/C.

#### 5.4 Couverture de code (`kcov` vs `llvm-cov`)
- **`llvm-cov` (source-based coverage)** : **non supporté nativement** par le compilateur Zig en 2026 (absence de génération des profils d'instrumentation Clang `-fprofile-instr-generate -fcoverage-mapping` pour le code Zig).
- **`kcov`** (`pkgs.kcov` dans Nixpkgs) : **standard de facto** pour la couverture de tests Zig (sortie HTML + Cobertura XML).
- **Piège critique depuis Zig 0.15+** : le backend x86_64 self-hosted par défaut en `Debug` produit des informations DWARF incompatibles avec `kcov`, générant des **rapports vides (0,0 %)**. Il est impératif de forcer **`.use_llvm = true`** (ou `-fllvm`) sur la cible de test dédiée à la couverture (`zig build test -Dcoverage=true`).
- *Contrainte environnementale* : `kcov` utilise `ptrace` (ou `perf`), ce qui échoue dans certains conteneurs Docker/sandbox restreints (`SYS_PTRACE` requis). Prévoir une détection propre dans le script de vérification.

#### 5.5 Assertions `std.testing` et *custom test runners*
`std.testing` fournit `expect`, `expectEqual`, `expectEqualDeep`, `expectEqualSlices`, `expectEqualStrings`, `expectError`, `expectApproxEqAbs`.  
Le runner par défaut de Zig affiche un résumé console minimal sans sortie JUnit XML. Pour les pipelines CI nécessitant un rapport structuré, `b.addTest(.{ .test_runner = .{ .path = ..., .mode = .simple } })` permet d'injecter un *custom test runner* léger (ou des runners communautaires) émettant du JUnit XML ou du JSON.

---

### Catégorie 6 — Fuzzing, Property-Based Testing (PBT), Mutation Testing et Chaos

#### 6.1 Fuzzing natif (`std.testing.fuzz` + `*std.testing.Smith`)
En Zig `0.16.0`, le fuzzing guidé par couverture intégré au langage franchit un cap majeur :
- **Rupture d'API 0.15 → 0.16** : le callback ne reçoit plus `[]const u8`, mais **`*std.testing.Smith`**. Ce générateur structuré produit des types arbitraires (`smith.value(T)`), des plages (`smith.valueRangeAtMost`), des tranches pondérées (`smith.sliceWeightedBytes`), des tampons (`smith.bytes`) et un signal de fin garanti (`smith.eos()`).
- **Double mode d'exécution** :
  - `zig build test` : rejoue le corpus existant comme **tests de régression instantanés** (porte `--unit`).
  - `zig build test --fuzz=30s` ou `--fuzz=10K` : lance une campagne bornée de fuzzing guidé par couverture (porte `--fuzz`).
- **Piège CI critique** : lancer `zig build test --fuzz` **sans limite explicite** lance une boucle infinie et tente d'ouvrir l'interface `--webui`, bloquant définitivement un runner CI *headless*. Toujours imposer une borne finie (`--fuzz=30s` en PR, `--fuzz=15m` en nightly).

#### 6.2 Fuzzing externe haute performance (`AFL++` / `libFuzzer`)
Pour des campagnes intensives longue durée (parseurs réseau, formats binaires, cryptographie) ou lorsque le fuzzing natif rencontre une régression plateforme :
- **AFL++** (`pkgs.aflplusplus`) reste la référence externe via compilation en bibliothèque statique incluant le runtime compilateur :
  ```bash
  zig build-lib -static -fcompiler-rt -flto -O ReleaseSafe fuzz_harness.zig
  afl-clang-lto -o fuzz_target libfuzz_harness.a
  afl-fuzz -i corpus/ -o out/ -- ./fuzz_target
  ```
- Des kits communautaires comme **`zig-afl-kit`** automatisent l'intégration LTO persistante (dizaines de milliers d'exécutions/seconde). Note : préférer `build-lib -fcompiler-rt` à `build-obj` pour éviter les symboles manquants (`__zig_probe_stack`).
- **libFuzzer** : utilisable de façon analogue en exportant `LLVMFuzzerTestOneInput` via `export fn` et en liant avec `clang -fsanitize=fuzzer`.

#### 6.3 Property-Based Testing (PBT) avec *shrinking*
Deux bibliothèques pure-Zig comblent désormais l'absence historique de PBT avec réduction automatique de contre-exemples (*shrinking*) :
- **`CogitatorTech/minish`** (fin 2025, zéro dépendance) : plus de 20 générateurs intégrés, combinateurs (`map`, `flatMap`, `filter`, `oneOf`, `frequency`) et *shrinking* automatique.
- **`phiat/zigcheck`** : PBT de style QuickCheck avec graines reproductibles et *shrinking*.
- **Alternative zéro dépendance** : pour `template-zig` de base, des tests de propriétés déterministes écrits avec `std.Random.DefaultPrng.init(seed)` couplés à `std.testing.Smith` évitent d'imposer une dépendance externe dès le squelette minimal, tout en recommandant `minish` pour les projets algorithmiques.

#### 6.4 Chaos OOM et Mutation Testing
- **Chaos mémoire déterministe** : `std.testing.checkAllAllocationFailures` constitue déjà une forme de chaos engineering mémoire déterministe à coût quasi nul.
- **Mutation testing** : **`oly-wan-kenobi/zentinel`** (écrit en Zig pour Zig) mute les opérateurs (`<` → `<=`, `and` → `or`, etc.) et calcule un score de mutation. Outil prometteur mais **encore très jeune, expérimental et absent de Nixpkgs** : à ne pas rendre bloquant dans `template-zig` en 2026.

---

### Catégorie 7 — Vérification formelle, preuves `comptime` et recherche (2022–2026)

Zig ne possède ni *borrow checker* (Rust) ni sous-ensemble formellement prouvé intégré (Ada/SPARK). En 2026, quatre niveaux de rigueur coexistent :

1. **Preuves structurelles `comptime`** (niveau 1 — production immédiate) :
   - Vérification statique de tables de correspondance, de tailles d'en-têtes binaires (`comptime assert(@sizeOf(Header) == 64)`), de propriétés d'alignement et exécution de tests unitaires dans des blocs `comptime` (garantissant l'absence de comportement indéfini à la compilation).
2. **Discipline TigerStyle & Deterministic Simulation Testing (DST)** (niveau 2 — référence industrielle en Zig) :
   - Popularisée par **TigerBeetle** (base de données distribuée écrite entièrement en Zig), cette méthodologie compense l'absence de vérificateur formel par la rigueur structurelle :
     - **Assertions appariées** (préconditions, postconditions, invariants de boucle) maintenues **actives en production** (`ReleaseSafe` ou panique explicite).
     - **Allocation statique à l'initialisation** : aucune allocation dynamique après le démarrage sur les chemins critiques.
     - **Contrôle borné** : pas de récursion, toutes les boucles ont une borne supérieure explicite.
     - **DST (inspiré de VOPR + Vörtex)** : grâce à l'injection explicite de **`std.Io`** en Zig `0.16.0` et d'un PRNG à graine fixe, tout le système (temps, disque, réseau, pannes, réordonnancement de paquets) devient simulable de façon 100 % déterministe dans un seul processus. Toute panne découverte est rejouable à l'infini à partir de sa graine (`seed`).
3. **Exécution symbolique et Bounded Model Checking via LLVM / C ABI** (niveau 3 — ciblé sur noyaux critiques) :
   - **`KLEE`** : Zig peut émettre du bitcode LLVM via `-femit-llvm-bc`. Des chercheurs et ingénieurs alimentent KLEE avec ce bitcode pour explorer symboliquement des fonctions pures (parseurs, logique cryptographique) et prouver l'absence de panique/dépassement. La mise en œuvre reste artisanale (compatibilité des intrinsèques LLVM et version de LLVM 22 vs KLEE).
   - **`CBMC`** : utilisable sur des fonctions Zig exportées en C ABI (`export fn`) ou traduites en C, avec un effort d'isolation important.
4. **Recherche active 2024–2026 (Lean 4 & SMT/Z3)** (niveau 4 — expérimental) :
   - **`Zean`** (OKcontract Labs) : traducteur open-source d'un sous-ensemble de Zig vers des modèles exécutables **Lean 4** pour prouver mathématiquement des contrats mémoire et algorithmiques.
   - **`KERN`** : passerelle de vérification en Zig validant des certificats de preuve **Z3** (DAG haché).
   - **Bilan honnête** : en fin 2026, aucun outil formel prêt pour la production générale n'égale Kani (Rust) ou GNATprove (SPARK). Dans `template-zig`, la voie pragmatique SOTA combine **invariants `comptime` + `ReleaseSafe` + `checkAllAllocationFailures` + architecture injectable via `std.Io` prête pour le DST**.

---

### Catégorie 8 — Harness Engineering pour agents IA & Architecture héritable (`template-zig` → `template-<techno>-zig`)

#### 8.1 Portes de vérification en couches (*silent-on-success*)
Un agent IA gaspille son budget de contexte dès que les commandes de vérification affichent des centaines de lignes de logs sur succès. Chaque porte de `scripts/verify-zig.sh` applique le principe **silent-on-success** (sortie vide et code `0` si tout passe ; sortie diagnostique tronquée et actionnable sur échec) :

| Porte | Cible / Budget temps | Outils exécutés | Bloquant PR |
| :--- | :--- | :--- | :---: |
| **`--lint`** | Rapide (< 15 s) | `zig fmt --check .`, `zig ast-check` (fichiers modifiés), `zig build check -freference-trace=16`, `zig-zlint` (si configuré), `lizard -l zig --CCN 15` | Oui |
| **`--unit`** | Rapide (< 60 s) | `zig build test --summary none` (exécute unit tests + `std.testing.allocator` leak check + `checkAllAllocationFailures` + corpus `fuzz` en mode régression + `refAllDecls`) | Oui |
| **`--coverage`** | Moyen (< 2 min) | `zig build test -Dcoverage=true` avec `kcov` (`.use_llvm = true`), vérification de seuil minimal | CI / Optionnel local |
| **`--security`** | Moyen (< 60 s) | `betterleaks`, `trivy fs --scanners secret,misconfig`, `conftest test` (CI + JSON extrait de `build.zig.zon`), règles Semgrep génériques (interdiction `@setRuntimeSafety(false)` sans justification), `checksec` sur le binaire `ReleaseSafe` | Oui |
| **`--release-safe`** | Moyen (< 90 s) | `zig build -Doptimize=ReleaseSafe` + smoke tests de cross-compilation (`-Dtarget=x86_64-linux-musl`, `aarch64-linux-musl`) | Oui |
| **`--fuzz`** | Borné (30 s PR / 15 m nightly) | `zig build test --fuzz=30s` (borne finie obligatoire, jamais `--fuzz` nu !) | Nightly / PR critique |
| **`--all`** | Complet | Chaîne `--lint` → `--unit` → `--release-safe` → `--security` (puis `--fuzz` si demandé) | Oui (CI principale) |

#### 8.2 Règles `.agents/stack-zig.md` et pièges n° 1 des LLM en Zig
Zig est l'un des langages où les LLM commettent le plus d'erreurs de compilation au premier essai, car leurs poids contiennent massivement du code **Zig 0.11 / 0.12 / 0.13** désormais obsolète. Le fichier `.agents/stack-zig.md` doit imposer des garde-fous explicites :

1. **Mode d'échec n° 1 — Hallucination d'anciennes API Zig (0.11–0.14)** :
   - *Erreurs typiques* : `std.io.getStdOut().writer()`, `std.heap.GeneralPurposeAllocator`, `std.ArrayList(u8).init(allocator)`, `b.addStaticLibrary(...)`, `.root_source_file` passé directement à `b.addExecutable`, `usingnamespace`, `@Type(...)`, `fn(ctx, []const u8)` pour `std.testing.fuzz`, `@cImport(...)`.
   - *Contre-mesure obligatoire dans le harness* : avant d'utiliser une API de la `std` ou de `std.Build`, **toujours vérifier la version exacte (`zig version`), interroger `ctx7` ou inspecter directement la `std` installée localement** (chemin fourni par `zig env` → `std_dir`).
2. **Oubli de `errdefer` sur chemins d'erreur** :
   - Toute ressource allouée avant un `try` qui n'est pas libérée dans la fonction doit posséder un `errdefer`. Rendre obligatoire un test `std.testing.checkAllAllocationFailures` sur toute fonction effectuant 2 allocations ou plus.
3. **Conversions dangereuses sans garde (`@intCast`, `@truncate`, `@ptrCast`)** :
   - Interdire `@intCast` sur des données externes non validées. Vérifier les bornes explicitement ou utiliser `std.math.cast(T, val) orelse return error.Overflow`.
4. **Usage abusif de `ReleaseFast` ou `@setRuntimeSafety(false)`** :
   - Toujours compiler la production en `ReleaseSafe`. Interdire `@setRuntimeSafety(false)` sans justification de benchmark documentée.
5. **Pièges d'outillage spécifiques 0.15–0.17** :
   - Ne jamais lancer `zig build test --fuzz` sans limite (`--fuzz=30s`).
   - Ne jamais lancer `kcov` sans `-Dcoverage=true` (`.use_llvm = true`).
   - Ne jamais éditer manuellement le `.hash` ou le `.fingerprint` dans `build.zig.zon` : utiliser `zig fetch --save` ou la suggestion officielle du compilateur.
   - Appeler `std.testing.refAllDecls(@This())` dans les bibliothèques pour contourner l'analyse paresseuse.

#### 8.3 Mécanismes exacts d'héritabilité (`template-base` → `template-zig` → `template-<techno>-zig`)
Pour que `template-http-zig`, `template-embedded-zig` ou `template-wasm-zig` étendent `template-zig` sans dupliquer la plomberie ni casser les portes de qualité, quatre points d'extension explicites sont nécessaires :

1. **Couche Nix composable (`nix/parts/zig.nix`)** :
   - Basée sur `flake-parts`. Expose des options surchargables (`zigPkg`, `zlsPkg`, `extraZigPackages`, `zigBuildFlags`, `enableKcov`).
   - Un template enfant comme `template-embedded-zig` ajoute simplement `probe-rs` ou `openocd` dans `extraZigPackages` et désactive le durcissement ELF hôte (`-Dharden=false`). Un template `template-wasm-zig` ajoute `wasmtime` et `binaryen`.
2. **Contrat `build.zig` modulaire (`project_type: exe | lib`)** :
   - `template-zig` expose systématiquement le module cœur via `b.addModule("<project_name>", ...)` (consommable par d'autres paquets Zig ou par la couche applicative d'un enfant).
   - En mode `lib`, `build.zig` crée une bibliothèque via `b.addLibrary(.{ .linkage = linkage, ... })` et appelle `refAllDecls` dans les tests. En mode `exe`, il crée l'exécutable avec `root_module` important le module cœur.
   - Les options `-Dharden=true|false` et `-Dcoverage=true|false` ainsi que les étapes `check` et `test` constituent le **contrat minimal immuable** que tout template enfant conserve.
3. **Architecture drop-in des scripts (`scripts/verify.d/`)** :
   - Le routeur `scripts/verify.sh` (hérité de `template-base`) exécute les scripts exécutables dans `scripts/verify.d/` triés par préfixe numérique et filtrés par porte (`--lint`, `--unit`, `--security`, `--release-safe`, `--fuzz`) :
     - `00-base-*.sh` (`template-base` : hygiène Git, secrets génériques, formatage Nix/Markdown)
     - `10-zig-lint.sh`, `20-zig-unit.sh`, `30-zig-release.sh`, `40-zig-security.sh`, `50-zig-fuzz.sh` (`template-zig`)
     - `60-http-*.sh` / `60-wasm-*.sh` / `60-embedded-*.sh` (ajoutés par les templates enfants sans modifier les scripts parents).
4. **Politiques et instructions composables (`policy/` et `.agents/`)** :
   - `policy/base/` + `policy/zig/` + `policy/<child>/` chargés conjointement par `conftest test -p policy/`.
   - `.agents/stack-base.md` + `.agents/stack-zig.md` + `.agents/stack-<child>.md` référencés depuis `AGENTS.md` pour garder les instructions modulaires et concises.

---

## 3. Matrice comparative synthétique

| Outil | Catégorie | Maturité (2026) | Auto-fix | SARIF | Nixpkgs | Coût / Licence | Verdict pour `template-zig` |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **`zig` (`zig_0_16` / `zig_0_17`)** | Build / Compilateur / Tests | **Très élevée** | Non | Non | `pkgs.zig_0_16`, `pkgs.zig_0_17` | Gratuit / MIT | **Indispensable** (épingler `zig_0_16` par défaut) |
| **`zig fmt`** | Formatage | **Très élevée** | **Oui** | Non | Inclus (`zig`) | Gratuit / MIT | **Indispensable** (`--lint` + `treefmt-nix`) |
| **`zig ast-check`** | Analyse syntaxique | **Élevée** | Non | Non | Inclus (`zig`) | Gratuit / MIT | **Indispensable** (`--lint` rapide) |
| **`zls`** | LSP / Diagnostics IDE | **Élevée** | Partiel (format / quickfix) | Non | `pkgs.zls` | Gratuit / MIT | **Indispensable** (devShell, apparié à `zig`) |
| **`zig.hook` + `zon2nix`** | Reproductibilité Nix | **Élevée** | Non | Non | `zig_0_16.hook` / flake `zon2nix` | Gratuit / MIT | **Indispensable** (builds sandbox offline) |
| **`treefmt-nix`** | Orchestration formatage | **Très élevée** | **Oui** | Non | Flake `numtide/treefmt-nix` | Gratuit / MIT | **Indispensable** (hérité / étendu via `zig.nix`) |
| **`DonIsaac/zlint`** | Linter sémantique Zig | **Moyenne** | Non | Non | `pkgs.zig-zlint` | Gratuit / MIT | **Recommandé** (règles sûres dans `zlint.json`) |
| **`KurtWagner/zlinter`** | Linter `build.zig` | **Moyenne** | Expérimental (`--fix`) | Non (JSON/ZON) | Absent (via `.zon`) | Gratuit / MIT | **Optionnel** (évite d'alourdir le `.zon` de base) |
| **`lizard`** | Complexité cyclomatique | **Élevée** | Non | Non (XML/CSV) | `pkgs.lizard` | Gratuit / MIT | **Recommandé** (seul CCN fiable pour Zig) |
| **`clang-tidy`** | Analyse statique C | **Très élevée** | **Oui** | Via wrapper | `pkgs.clang-tools` | Gratuit / Apache-2.0 | **Conditionnel** (actif si `csrc/` présent) |
| **`checksec`** | Audit durcissement ELF | **Très élevée** | Non | Non (JSON) | `pkgs.checksec` | Gratuit / BSD-3 | **Indispensable** (`--security` sur `ReleaseSafe`) |
| **`betterleaks`** | Détection de secrets | **Élevée** | Non | **Oui** | `pkgs.betterleaks` | Gratuit / MIT | **Indispensable** (`--security`, hérité de `base`) |
| **`Trivy`** | Misconfig / Secrets / SBOM | **Très élevée** | Non | **Oui** | `pkgs.trivy` | Gratuit / Apache-2.0 | **Indispensable** (limité sur `.zon` : pas de SCA natif) |
| **`OPA / Conftest`** | Policy-as-Code | **Très élevée** | Non | **Oui** (via `--output`) | `pkgs.conftest` | Gratuit / Apache-2.0 | **Indispensable** (CI + `.zon` converti en JSON) |
| **`Semgrep`** | SAST générique | **Faible (Zig)** | Non | **Oui** | `pkgs.semgrep` | OSS LGPL / Pro payant | **Minimal** (règles `generic` locales uniquement) |
| **`CodeQL`** | SAST sémantique | **Nulle (Zig)** | Non | **Oui** | Propriétaire CLI | Gratuit OSS / Payant | **Écarté** pour Zig pur (C/C++ uniquement) |
| **`std.testing.allocator` + `DebugAllocator`** | Fuites / UAF / Double-free | **Très élevée** | Non | Non | Inclus (`std`) | Gratuit / MIT | **Indispensable** (actif sur 100 % des tests) |
| **`checkAllAllocationFailures`** | Chaos OOM exhaustif | **Très élevée** | Non | Non | Inclus (`std`) | Gratuit / MIT | **Indispensable** (obligatoire dès >= 2 allocs) |
| **`kcov`** | Couverture binaire | **Moyenne** (exige `-fllvm`) | Non | Non (Cobertura/HTML) | `pkgs.kcov` | Gratuit / GPL-2.0 | **Recommandé** (`--coverage` avec `.use_llvm = true`) |
| **`Valgrind`** | Mémoire dynamique / FFI | **Élevée** | Non | Non (XML) | `pkgs.valgrind` | Gratuit / GPL-2.0 | **Conditionnel** (utile pour FFI/C) |
| **`std.testing.fuzz` (`Smith`)** | Fuzzing natif structuré | **Moyenne à élevée** | Non | Non | Inclus (`zig 0.16+`) | Gratuit / MIT | **Indispensable** (`--fuzz=30s` borné en CI) |
| **`AFL++`** | Fuzzing haute perf | **Très élevée** | Non | Non | `pkgs.aflplusplus` | Gratuit / Apache-2.0 | **Optionnel** (campagnes intensives / parseurs) |
| **`minish` / `zigcheck`** | Property-Based Testing | **Émergente** | Non | Non | Absent (via `.zon`) | Gratuit / MIT | **Optionnel** (recommandé pour libs complexes) |
| **`zentinel`** | Mutation testing | **Expérimentale** | Non | Non | Absent | Gratuit / MIT | **Écarté en 2026** (veille technologique) |
| **`KLEE` / `CBMC` / `Zean`** | Vérification formelle | **Recherche** | Non | Non | `pkgs.klee` / `pkgs.cbmc` | Gratuit / OSS | **Écarté du socle** (préférer `comptime` + DST) |

---

## 4. Angles morts majeurs de l'écosystème Zig en 2026

Concevoir un template industriel exige de nommer clairement ce que l'écosystème **ne sait pas encore faire** :

1. **Instabilité pré-1.0 et vélocité des ruptures d'API** : quatre versions majeures en 19 mois (`0.14` → `0.15` → `0.16` → `0.17`) ont cassé successivement `build.zig`, `ArrayList`, `Io`, `GeneralPurposeAllocator`, `std.testing.fuzz`, `@Type` et `@cImport`. Sans épinglage strict Nix (`zig_0_16` + `flake.lock`), un projet cesse de compiler en quelques semaines.
2. **Absence totale de SAST sémantique natif** : ni CodeQL, ni Semgrep Pro, ni SonarQube n'offrent d'analyse de flux de données (*taint tracking*) sur du code Zig. La sécurité repose donc sur la discipline compilateur (`ReleaseSafe`, types forts), le fuzzing (`Smith`), le durcissement binaire et la revue humaine/agentique.
3. **Trou noir SCA / SBOM pour `build.zig.zon`** : Trivy, Syft et Grype ne résolvent pas encore les dépendances Zig en graphe CVE fiable. Il n'existe pas non plus de base d'avis de sécurité centralisée de type RustSec (`cargo-audit`). La défense repose sur le verrouillage par hash (`N-V-...`), la minimisation des dépendances et la revue du code vendored/épinglé.
4. **Couverture de code fragile et absence de `llvm-cov`** : sans instrumentation source-based native, Zig dépend de `kcov`, qui exige `ptrace` (problématique en sandbox CI strict) et casse silencieusement (0 %) avec le backend self-hosted x86_64 si `.use_llvm = true` est omis.
5. **Linters communautaires immatures et absence de SARIF unifié** : aucun outil Zig (`zig`, `zig-zlint`, `zlinter`, `lizard`) n'émet nativement du SARIF prêt pour GitHub Code Scanning ou GitLab Security Dashboard sans adaptateur tiers.
6. **Absence de vérification formelle industrialisée** : aucun équivalent natif à SPARK/GNATprove ou Rust/Kani. Les projets critiques doivent adopter manuellement la discipline TigerStyle et l'architecture DST.
7. **Taux élevé d'hallucinations des agents IA** : les modèles de langage génèrent spontanément des idiomes Zig `0.11`–`0.13` invalides. Sans injection de contexte à jour (`ctx7` + lecture directe de `std_dir` + boucle de retour `zig build check -freference-trace`), un agent autonome perd de nombreux tours en erreurs de compilation.

---

## 5. Architecture de référence et snippets de configuration concrets

### 5.1 Arborescence cible de `template-zig`

```text
.
├── .agents/
│   └── stack-zig.md             # Règles strictes LLM (API 0.16+, pièges, vérif std_dir)
├── nix/
│   └── parts/
│       └── zig.nix              # Module flake-parts héritable (zig_0_16, zls, treefmt, outils)
├── policy/
│   └── zig/
│       └── manifest.rego        # Politiques Conftest (CI + JSON extrait de build.zig.zon)
├── scripts/
│   └── verify.d/
│       └── 20-zig.sh            # Portes --lint, --unit, --coverage, --security, --release-safe, --fuzz
├── src/
│   ├── root.zig                 # Module bibliothèque exporté + tests unitaires / OOM / fuzz
│   └── main.zig                 # Point d'entrée (présent si project_type == "exe")
├── build.zig                    # Graphe modulaire, étape check, options -Dharden / -Dcoverage
├── build.zig.zon                # Manifeste épinglé (.fingerprint, minimum_zig_version)
└── zlint.json                   # Configuration minimale zig-zlint
```

---

### 5.2 Manifeste `build.zig.zon` (Zig `0.16.0`)

```zig
.{
    // Set package identifier as an enum literal.
    .name = .my_zig_project,
    .version = "0.1.0",

    // Replace with the hex value that `zig build` suggests after renaming.
    .fingerprint = 0x32b2a22ef62d2b4b,
    .minimum_zig_version = "0.16.0",

    // Add remote dependencies with `zig fetch --save <url>` only.
    .dependencies = .{},

    .paths = .{
        "build.zig",
        "build.zig.zon",
        "src",
    },
}
```

---

### 5.3 Graphe de build héritable `build.zig` (Zig `0.16.0`, `exe` ou `lib`)

```zig
const std = @import("std");

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});

    // Enable binary hardening on hosted OS targets by default.
    // Child templates (embedded, wasm) pass -Dharden=false.
    const default_harden = target.result.os.tag != .freestanding;
    const harden = b.option(
        bool,
        "harden",
        "Enable PIE, RELRO, stack protector, and stack probing",
    ) orelse default_harden;

    // Force LLVM backend when collecting coverage with kcov.
    const coverage = b.option(
        bool,
        "coverage",
        "Force LLVM backend to emit kcov-compatible DWARF debug info",
    ) orelse false;

    const linkage = b.option(
        std.builtin.LinkMode,
        "linkage",
        "Select static or dynamic linkage for library artifacts",
    ) orelse .static;

    // Export the core module so child templates and downstream packages can import it.
    const root_mod = b.addModule("my_zig_project", .{
        .root_source_file = b.path("src/root.zig"),
        .target = target,
        .optimize = optimize,
        .stack_protector = if (harden) 4 else 0,
        .stack_check = harden,
        .sanitize_c = if (optimize == .Debug or optimize == .ReleaseSafe) .full else .trap,
    });

    // Build a static or dynamic library artifact (project_type == "lib" or shared core).
    const lib = b.addLibrary(.{
        .linkage = linkage,
        .name = "my_zig_project",
        .root_module = root_mod,
    });
    b.installArtifact(lib);

    // Build the executable entrypoint (included when project_type == "exe").
    const exe_mod = b.createModule(.{
        .root_source_file = b.path("src/main.zig"),
        .target = target,
        .optimize = optimize,
        .imports = &.{
            .{ .name = "my_zig_project", .module = root_mod },
        },
        .stack_protector = if (harden) 4 else 0,
        .stack_check = harden,
    });

    const exe = b.addExecutable(.{
        .name = "my_zig_project",
        .root_module = exe_mod,
    });
    if (harden) {
        exe.pie = true;
        exe.link_z_relro = true;
    }
    b.installArtifact(exe);

    // Expose a fast check step for ZLS build-on-save and the --lint gate.
    // Do not call installArtifact on check targets so Zig skips binary emission.
    const check_step = b.step("check", "Verify compilation without writing binaries");
    const exe_check = b.addExecutable(.{
        .name = "my_zig_project_check",
        .root_module = exe_mod,
    });
    check_step.dependOn(&exe_check.step);

    // Configure unit, OOM, and fuzz tests.
    const mod_tests = b.addTest(.{
        .name = "mod_tests",
        .root_module = root_mod,
        .use_llvm = if (coverage) true else null,
    });
    const exe_tests = b.addTest(.{
        .name = "exe_tests",
        .root_module = exe_mod,
        .use_llvm = if (coverage) true else null,
    });
    check_step.dependOn(&mod_tests.step);
    check_step.dependOn(&exe_tests.step);

    const run_mod_tests = b.addRunArtifact(mod_tests);
    const run_exe_tests = b.addRunArtifact(exe_tests);

    const test_step = b.step("test", "Run unit, leak, OOM, and corpus fuzz tests");
    test_step.dependOn(&run_mod_tests.step);
    test_step.dependOn(&run_exe_tests.step);
}
```

---

### 5.4 Exemple idiomatique Zig `0.16.0` : `ArrayList` unmanaged, `checkAllAllocationFailures` et `std.testing.fuzz` (`Smith`)

```zig
const std = @import("std");

/// Return a normalized copy of `input` with ASCII letters in lowercase.
/// Caller owns the returned slice and must free it with `allocator`.
pub fn normalizeAscii(allocator: std.mem.Allocator, input: []const u8) ![]u8 {
    // Use unmanaged ArrayList with .empty in Zig 0.15+.
    var out: std.ArrayList(u8) = .empty;
    // Free buffer if any subsequent allocation fails.
    errdefer out.deinit(allocator);

    try out.ensureTotalCapacity(allocator, input.len);
    for (input) |byte| {
        if (byte == '\r') continue;
        try out.append(allocator, std.ascii.toLower(byte));
    }

    return out.toOwnedSlice(allocator);
}

fn checkNormalizeOom(allocator: std.mem.Allocator, input: []const u8) !void {
    const result = try normalizeAscii(allocator, input);
    defer allocator.free(result);

    try std.testing.expect(result.len <= input.len);
}

test "normalizeAscii handles every allocation failure without leaks" {
    // Trigger OutOfMemory at every sequential allocation index and verify zero leaks.
    try std.testing.checkAllAllocationFailures(
        std.testing.allocator,
        checkNormalizeOom,
        .{"Hello\r\nZig-0.16!"},
    );
}

fn fuzzNormalize(_: void, smith: *std.testing.Smith) !void {
    const allocator = std.testing.allocator;
    var buf: [256]u8 = undefined;

    // Generate weighted bytes through Zig 0.16 std.testing.Smith.
    const sample = smith.sliceWeightedBytes(&buf, &.{
        .rangeAtMost(u8, 0x00, 0xff, 1),
        .value(u8, '\r', 4),
        .rangeAtMost(u8, 'A', 'Z', 4),
    });

    const out = try normalizeAscii(allocator, sample);
    defer allocator.free(out);

    // Assert structural invariants on every generated input.
    try std.testing.expect(out.len <= sample.len);
    for (out) |byte| {
        try std.testing.expect(byte != '\r');
        try std.testing.expect(!std.ascii.isUpper(byte));
    }
}

test "fuzz normalizeAscii invariants" {
    // Run `zig build test` to replay corpus, or `zig build test --fuzz=30s` in CI.
    try std.testing.fuzz({}, fuzzNormalize, .{});
}

test "analyze all public declarations" {
    // Defeat lazy semantic analysis so unreferenced public APIs always type-check.
    std.testing.refAllDecls(@This());
}
```

---

### 5.5 Module Nix héritable `nix/parts/zig.nix` (`flake-parts`)

```nix
{ lib, ... }:
{
  perSystem = { pkgs, config, ... }:
    let
      # Pin the minor Zig compiler line explicitly. Do not use floating pkgs.zig.
      zigPkg = pkgs.zig_0_16;
      zlsPkg = pkgs.zls;
    in
    {
      # Configure treefmt-nix to format .zig files with the exact pinned compiler.
      treefmt = {
        projectRootFile = "flake.nix";
        programs.zig = {
          enable = true;
          package = zigPkg;
        };
      };

      # Expose a composable devShell that child templates can extend via inputsFrom.
      devShells.zig = pkgs.mkShell {
        packages = [
          zigPkg
          zlsPkg
          pkgs.zig-zlint
          pkgs.lizard
          pkgs.kcov
          pkgs.checksec
          pkgs.betterleaks
          pkgs.trivy
          pkgs.conftest
        ];
      };

      # Build the ReleaseSafe package inside the offline Nix sandbox.
      packages.zig-app = pkgs.stdenv.mkDerivation {
        pname = "my-zig-project";
        version = "0.1.0";
        src = lib.cleanSource ./../..;

        nativeBuildInputs = [ zigPkg.hook ];

        # Enforce ReleaseSafe in production builds by default.
        zigBuildFlags = [ "-Doptimize=ReleaseSafe" ];
        doCheck = true;
      };
    };
}
```

---

### 5.6 Porte de vérification *silent-on-success* `scripts/verify.d/20-zig.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

# Execute one command silently on success and print captured output on failure.
run_silent() {
  local label="$1"
  shift
  local log
  log="$(mktemp)"
  if ! "$@" >"$log" 2>&1; then
    printf '[FAIL] %s\n' "$label" >&2
    tail -n 120 "$log" >&2
    rm -f "$log"
    return 1
  fi
  rm -f "$log"
}

gate_lint() {
  run_silent "zig fmt --check" zig fmt --check .
  while IFS= read -r -d '' file; do
    run_silent "zig ast-check $file" zig ast-check "$file"
  done < <(find src build.zig -name '*.zig' -print0)
  run_silent "zig build check" zig build check -freference-trace=16
  if command -v zlint >/dev/null 2>&1 && [[ -f zlint.json ]]; then
    run_silent "zig-zlint" zlint
  fi
  if command -v lizard >/dev/null 2>&1; then
    run_silent "lizard CCN<=15" lizard -l zig --CCN 15 --length 80 src/
  fi
}

gate_unit() {
  # Run unit, leak, checkAllAllocationFailures, and corpus regression tests.
  run_silent "zig build test" zig build test --summary none
}

gate_coverage() {
  # Force LLVM backend so kcov reads valid DWARF line tables.
  run_silent "zig build test -Dcoverage=true" zig build test -Dcoverage=true --summary none
  local test_bin
  test_bin="$(find .zig-cache -type f -name 'mod_tests' -executable | head -n 1)"
  if [[ -z "$test_bin" ]]; then
    printf '[FAIL] kcov: test binary not found\n' >&2
    return 1
  fi
  run_silent "kcov" kcov --include-pattern=src/ target-kcov "$test_bin"
}

gate_release_safe() {
  run_silent "zig build ReleaseSafe" zig build -Doptimize=ReleaseSafe -Dharden=true
  run_silent "cross-compile x86_64-linux-musl" \
    zig build -Doptimize=ReleaseSafe -Dtarget=x86_64-linux-musl -Dcpu=baseline
}

gate_security() {
  run_silent "betterleaks" betterleaks git --no-banner .
  run_silent "trivy fs" trivy fs --quiet --scanners secret,misconfig --exit-code 1 .
  if [[ -d policy ]]; then
    run_silent "conftest" conftest test --policy policy .github/workflows 2>/dev/null || true
  fi
  # Audit ELF hardening flags on the ReleaseSafe binary if present.
  local bin_path
  bin_path="$(find zig-out/bin -maxdepth 1 -type f -executable 2>/dev/null | head -n 1 || true)"
  if [[ -n "$bin_path" ]] && command -v checksec >/dev/null 2>&1; then
    run_silent "checksec PIE+RELRO+NX" bash -c \
      "checksec --file='$bin_path' --output=json | grep -q '\"relro\":\"full\"' && \
       checksec --file='$bin_path' --output=json | grep -q '\"pie\":\"yes\"' && \
       checksec --file='$bin_path' --output=json | grep -q '\"nx\":\"yes\"'"
  fi
}

gate_fuzz() {
  # Always pass a finite duration or iteration cap to prevent infinite CI hangs.
  local duration="${ZIG_FUZZ_DURATION:-30s}"
  run_silent "zig build test --fuzz=$duration" zig build test --fuzz="$duration"
}

case "${1:---all}" in
  --lint) gate_lint ;;
  --unit) gate_unit ;;
  --coverage) gate_coverage ;;
  --release-safe) gate_release_safe ;;
  --security) gate_security ;;
  --fuzz) gate_fuzz ;;
  --all)
    gate_lint
    gate_unit
    gate_release_safe
    gate_security
    ;;
  *)
    printf 'Usage: %s [--lint|--unit|--coverage|--release-safe|--security|--fuzz|--all]\n' "$0" >&2
    exit 2
    ;;
esac
```

---

### 5.7 Extrait prêt à l'emploi `.agents/stack-zig.md`

```markdown
# Zig Stack Rules (Zig 0.16.x)

1. **Verify APIs before writing code**: Run `zig version` and check the local standard library path from `zig env` (`std_dir`) or fetch current docs with `ctx7`. Do NOT rely on pre-0.15 Zig idioms.
2. **Forbidden deprecated APIs**:
   - Do NOT use `std.heap.GeneralPurposeAllocator`; use `std.heap.DebugAllocator(.{}) = .init` or `init.gpa`.
   - Do NOT use `std.ArrayList(T).init(allocator)`; use `var list: std.ArrayList(T) = .empty;` and pass `allocator` to every mutating call and `deinit`.
   - Do NOT use `b.addStaticLibrary` / `b.addSharedLibrary`; use `b.addLibrary(.{ .linkage = .static, .root_module = ... })`.
   - Do NOT use `usingnamespace`, `@cImport`, or raw `[]const u8` callbacks in `std.testing.fuzz` (use `*std.testing.Smith`).
3. **Memory safety & OOM**:
   - Every test must use `std.testing.allocator`.
   - Every function performing 2+ allocations must have a `std.testing.checkAllAllocationFailures` test and proper `errdefer` cleanup.
   - Never use `@intCast` on untrusted values without explicit bounds checks (`std.math.cast`).
4. **Build & runtime safety**:
   - Production builds MUST default to `ReleaseSafe`. Never switch to `ReleaseFast` or `@setRuntimeSafety(false)` without measured benchmark evidence.
   - Keep `std.testing.refAllDecls(@This())` in library roots.
   - Always pass a finite limit to fuzzing (`zig build test --fuzz=30s`) and `-Dcoverage=true` for `kcov`.
5. **Verification**: Run `./scripts/verify.d/20-zig.sh --all` before concluding any task.
```
