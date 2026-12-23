"""Blanks out the parts of a shell command that only mention a path.

Reads a command on stdin for claude-credentials-guard.sh and prints it with
these spots replaced by `x`, so the guard's scan of the text skips them:

- the message or body given to git commit, git tag, gh or hc send
- the pattern given to grep or rg
- a heredoc written to a file, or fed to one of the message commands

Everything else is left for the scan. That includes anything unfamiliar: this
script accepts a small set of syntax, commands and options, and exits with an
error on the rest, which makes the guard scan the untouched command. Exempt
text could still be used by another command on the same line, so every command
on the line has to be one listed below.
"""

import re
import sys

# `$_` isn't accepted: it repeats the last command's final word, which may be
# exempt text.
VARIABLE = re.compile(
    r"\$(?!_(?![A-Za-z0-9_])|\{_\})"
    r"(?:[A-Za-z_][A-Za-z0-9_]*(?![A-Za-z0-9_\[])|\{[A-Za-z_][A-Za-z0-9_]*\}|\?)"
)
PLAIN = re.compile(r"[A-Za-z0-9_./:,@%+=~#-]+")
# Unquoted characters that can turn one word into several, or none.
GLOB = re.compile(r"[*?\[\]^]")
DUPLICATE = re.compile(r"[0-9]?>&[0-9](?=[ \t\n;|&]|\Z)")
OUTPUT = re.compile(r"(?:&>>?|[0-9]?>[>|]?)[ \t]*")
INPUT = re.compile(r"[0-9]?<(?![<&>(])[ \t]*")
HEREDOC = re.compile(r"<<(-?)[ \t]*(['\"]?)([A-Za-z0-9_]+)\2(?=[ \t\n;|&>])")
MESSAGE_HEREDOC = re.compile(r"\$\(cat <<(-?)[ \t]*(['\"]?)([A-Za-z0-9_]+)\2\n")
MESSAGE_HEREDOC_END = re.compile(r"[ \t\n]*\)")
# What the shell acts on in a heredoc whose delimiter isn't quoted.
HEREDOC_EXPANSION = re.compile(r"[`\\]|\$[^A-Za-z0-9_ ]|\$[A-Za-z0-9_]+\[")

GIT_READS = {"add", "push", "status", "log", "diff", "show", "rev-parse"}
HARMLESS = {"cd", "ls", "pwd", "true", "echo"}


class Unfamiliar(Exception):
    pass


class Word:
    def __init__(self, start):
        self.start = start
        self.end = start
        self.text = ""
        self.single = True  # False if the shell may split, expand or drop it


class Command:
    def __init__(self, piped=False):
        self.words = []
        self.heredocs = []  # (start, end) of each body
        self.writes = False  # sends output to a file
        self.piped = piped  # reads the output of the command before it

    def texts(self):
        return [word.text for word in self.words]


class Options:
    """The options a command may have next to exempt text."""

    def __init__(self, flags="(?!)", messages="(?!)", values="", numbers=""):
        self.flags = re.compile(flags)
        self.messages = re.compile(messages)
        self.values = set(values.split())
        self.numbers = set(numbers.split())


GIT_MESSAGE = Options(
    flags="-[aqsvn]+|--(amend|no-edit|no-verify|allow-empty|signoff|quiet|all|annotate)",
    messages="-[aqsvn]*m|--message",
    values="-F --file --author --date",
)
GH_VALUES = "-R --repo -F --body-file --attach -m --milestone -T --template"
GH_CREATE = Options(
    flags="-[df]|--(draft|fill|dry-run)",
    messages="-b|--body|-t|--title",
    values=GH_VALUES + " -B --base -H --head -l --label -a --assignee -r --reviewer"
    " -p --project",
)
GH_EDIT = Options(
    messages="-b|--body|-t|--title",
    values=GH_VALUES + " -B --base --add-label --remove-label --add-assignee"
    " --remove-assignee --add-reviewer --remove-reviewer",
)
GH_COMMENT = Options(flags="--edit-last", messages="-b|--body", values=GH_VALUES)
GH_REVIEW = Options(
    flags="-[acr]|--(approve|comment|request-changes)", messages="-b|--body", values=GH_VALUES
)
# `gh release create` is left out because its operands are files to upload.
GH = {
    ("pr", "create"): GH_CREATE,
    ("pr", "edit"): GH_EDIT,
    ("pr", "comment"): GH_COMMENT,
    ("pr", "review"): GH_REVIEW,
    ("issue", "create"): GH_CREATE,
    ("issue", "edit"): GH_EDIT,
    ("issue", "comment"): GH_COMMENT,
}
HC_SEND = Options(flags="--force|--json|--wait", values="--if --timeout")
GREP = Options(
    flags="-[nrRiIwlLcHhoEFPsvq]+|-[ABCm][0-9]+|--(include|exclude|exclude-dir|color)=.*",
    numbers="-A -B -C -m",
)
RG = Options(
    flags="-[nNiwlcoFsSuvHIPU]+|-[ABCm][0-9]+|--(hidden|no-ignore)|--(glob|type)=.*",
    values="-g --glob -t --type",
    numbers="-A -B -C -m",
)


class Parser:
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.pending = []

    def match(self, pattern):
        found = pattern.match(self.text, self.pos)
        if found:
            self.pos = found.end()
        return found

    def take(self, token):
        if not self.text.startswith(token, self.pos):
            return False
        self.pos += len(token)
        return True

    def parse(self):
        """Returns the simple commands of the line."""
        if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", self.text):
            raise Unfamiliar("control character")
        commands = [Command()]
        while self.pos < len(self.text):
            if self.take("\n"):
                for command, *delimiter in self.pending:
                    command.heredocs.append(self.read_body(*delimiter))
                self.pending = []
                commands.append(Command())
            elif self.take(" ") or self.take("\t") or self.take("\\\n"):
                pass
            elif self.take("&&") or self.take("||") or self.take(";"):
                commands.append(Command())
            elif self.take("|"):
                commands.append(Command(piped=True))
            elif self.text[self.pos] == "#":
                raise Unfamiliar("comment")
            else:
                self.read_part(commands[-1])
        if self.pending:
            raise Unfamiliar("heredoc without a body")
        return [c for c in commands if c.words or c.heredocs or c.writes or c.piped]

    def read_part(self, command):
        """Reads one word or redirection."""
        heredoc = self.match(HEREDOC)
        if heredoc:
            self.pending.append((command,) + heredoc.groups())
        elif self.match(DUPLICATE):
            pass
        elif self.match(OUTPUT):
            if self.read_word().text != "/dev/null":
                command.writes = True
        elif self.match(INPUT):
            if self.read_word().text != "/dev/null":
                raise Unfamiliar("input file")
        else:
            command.words.append(self.read_word())

    def read_body(self, tabs, quoted, delimiter, substituted=False):
        """Reads a heredoc's lines and returns where its body starts and ends."""
        start = self.pos
        while self.pos < len(self.text):
            line_start = self.pos
            end = self.text.find("\n", self.pos)
            end = len(self.text) if end < 0 else end
            line = self.text[line_start:end]
            if (line.lstrip("\t") if tabs else line) == delimiter:
                self.pos = end
                if not quoted and HEREDOC_EXPANSION.search(self.text[start:line_start]):
                    raise Unfamiliar("expansion in a heredoc")
                return start, line_start
            # Inside `$(...)`, bash also ends the heredoc at `EOF)`.
            if substituted and line.lstrip("\t").startswith(delimiter):
                raise Unfamiliar("line that may end the heredoc")
            self.pos = end + 1
        raise Unfamiliar("unterminated heredoc")

    def read_word(self):
        word = Word(self.pos)
        while self.pos < len(self.text) and self.text[self.pos] not in " \t\n;|&<>":
            if self.take("\\\n"):
                continue
            plain = self.match(PLAIN)
            if plain:
                word.text += plain.group()
            elif self.match(VARIABLE):
                word.text += "$"
                word.single = False
            elif self.match(GLOB):
                word.text += "*"
                word.single = False
            elif self.take("\\"):
                word.text += self.text[self.pos : self.pos + 1]
                self.pos += 1
            elif self.take("'"):
                end = self.text.find("'", self.pos)
                if end < 0:
                    raise Unfamiliar("unclosed quote")
                word.text += self.text[self.pos : end]
                self.pos = end + 1
            elif self.take('"'):
                self.read_double_quoted(word)
            else:
                raise Unfamiliar(self.text[self.pos])
        if self.pos == word.start:
            raise Unfamiliar("missing word")
        word.end = self.pos
        if word.text.isdigit() and self.text.startswith(("<", ">", "&>"), self.pos):
            raise Unfamiliar("number the shell reads as part of a redirection")
        if self.pending and "\n" in self.text[word.start : word.end]:
            raise Unfamiliar("line break before a heredoc's body")
        return word

    def read_double_quoted(self, word):
        while not self.take('"'):
            if self.pos >= len(self.text):
                raise Unfamiliar("unclosed quote")
            following = self.text[self.pos + 1 : self.pos + 2]
            heredoc = self.match(MESSAGE_HEREDOC)
            if heredoc:
                start, end = self.read_body(*heredoc.groups(), substituted=True)
                word.text += self.text[start:end]
                if not self.match(MESSAGE_HEREDOC_END):
                    raise Unfamiliar("command after a heredoc")
            elif self.match(VARIABLE):
                word.text += "$"
            elif self.take("\\"):
                word.text += following if following in '$`"\\' else "\\" + following
                self.pos += 1
            elif self.text[self.pos] == "`":
                raise Unfamiliar("expansion")
            elif self.text[self.pos] == "$" and following not in ' "0123456789':
                raise Unfamiliar("expansion")
            else:
                word.text += self.text[self.pos]
                self.pos += 1


def split_arguments(words, options):
    """Returns (message words, operands). Every word must be accounted for, so
    an option's value is never mistaken for an operand or the reverse."""
    if not all(word.single for word in words):
        raise Unfamiliar("words may shift when expanded")
    messages, operands = [], []
    words = iter(words)
    for word in words:
        text = word.text
        name, equals, _ = text.partition("=")
        if options.messages.fullmatch(text):
            messages.append(next(words))
        elif equals and name.startswith("--") and options.messages.fullmatch(name):
            messages.append(word)
        elif text in options.values:
            next(words)
        elif text in options.numbers:
            if not re.fullmatch("[0-9]+", next(words).text):
                raise Unfamiliar("option without a number")
        elif not text.startswith("-"):
            operands.append(word)
        elif not options.flags.fullmatch(text):
            raise Unfamiliar(text)
    return messages, operands


def mentions(command):
    """Returns the exempt (start, end) spots of a command."""
    texts = command.texts()
    name = texts[0] if texts else ""
    arguments = command.words[1:]
    if command.writes:
        raise Unfamiliar("output file")

    if name in ("grep", "rg") and not command.heredocs:
        _, operands = split_arguments(arguments, GREP if name == "grep" else RG)
        if not operands or not operands[0].text:
            raise Unfamiliar("no pattern")
        return [(operands[0].start, operands[0].end)]
    if command.piped:
        numeric = all(re.fullmatch("-[ncl]?[0-9]*|[0-9]+", text) for text in texts[1:])
        if name in ("head", "tail", "wc") and numeric:
            return []
        raise Unfamiliar("piped input")
    if name in HARMLESS and not command.heredocs:
        return []

    if name == "git":
        if texts[1:2] == ["-C"]:
            arguments = arguments[2:]
        subcommand = arguments[0].text if arguments else ""
        if subcommand in GIT_READS and not command.heredocs:
            # --pathspec-from-file could take file names from a commit message.
            if any(text.startswith("--pa") for text in texts):
                raise Unfamiliar("list of paths")
            return []
        if subcommand not in ("commit", "tag"):
            raise Unfamiliar("git command")
        messages, _ = split_arguments(arguments[1:], GIT_MESSAGE)
    elif name == "gh" and tuple(texts[1:3]) in GH:
        messages, _ = split_arguments(arguments[2:], GH[tuple(texts[1:3])])
    elif name in ("hc", "~/.local/bin/hc") and texts[1:2] == ["send"]:
        _, operands = split_arguments(arguments[1:], HC_SEND)
        messages = operands[1:]
    else:
        raise Unfamiliar(name)
    return [(word.start, word.end) for word in messages] + command.heredocs


def stores_heredoc(command):
    """True for `cat > file` and `tee file`, which only write their heredoc."""
    texts = command.texts()
    stores = texts == ["cat"] and command.writes or texts[:1] == ["tee"] and len(texts) > 1
    return bool(command.heredocs and stores)


def find_mentions(commands):
    if not any(stores_heredoc(command) for command in commands):
        return [spot for command in commands for spot in mentions(command)]
    # Nothing that could read the file back may run on the same line.
    spots = []
    for command in commands:
        if command.piped:
            raise Unfamiliar("pipe next to a written file")
        if stores_heredoc(command):
            spots += command.heredocs
        elif command.texts()[:1] not in (["cd"], ["mkdir"]) or command.heredocs:
            raise Unfamiliar("command next to a written file")
    return spots


def main():
    text = sys.stdin.read()
    for start, end in sorted(find_mentions(Parser(text).parse()), reverse=True):
        text = text[:start] + "x" + text[end:]
    print(text)


main()
