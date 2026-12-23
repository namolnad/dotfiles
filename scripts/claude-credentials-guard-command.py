"""Finds the credentials files a shell command would touch.

Reads a command on stdin for claude-credentials-guard.sh and prints `allow`, or
`deny <word>` naming the first credentials path used as a file. The command is
split by shell quoting rules, so a path that is only mentioned (in a heredoc
body, a commit message, a comment, a search pattern) isn't taken for a file.

Exits with an error when the command can't be parsed. The caller then falls
back to scanning the raw text, so confusion leads to a refusal.
"""

import os
import re
import sys

# Commands that run text as shell or take file names from it. Any mention of a
# credentials path in their strings or input counts as using the file.
RUNNERS = set(
    "bash sh zsh dash ksh fish eval source . trap su ssh xargs parallel watch"
    " tmux screen script expect docker podman kubectl kamal find fd read"
    " mapfile readarray tar cpio rsync ed ex vi vim nvim".split()
)
INTERPRETERS = set(
    "python ruby perl node deno bun php swift osascript irb rails awk gawk mawk".split()
)
# Commands that run the command given in their own arguments.
WRAPPERS = set(
    "sudo doas env command builtin exec nohup nice time timeout gtimeout caffeinate"
    " bundle uv mise npx direnv arch stdbuf".split()
)
KEYWORDS = set("if then elif else while until do ! {".split())
GROUP_ENDS = set(") } done fi esac".split())
FILE_COMMANDS = set(
    "cat bat cp mv ln rm less more head tail sed tac nl od xxd hexdump strings"
    " base64 install ditto open touch chmod chown stat file wc diff cmp"
    " openssl shred tee dd".split()
)
GREPS = set("grep egrep fgrep rg ag".split())
AWKS = set("awk gawk mawk".split())
MESSAGE_COMMANDS = set("git gh hc".split())
# The git commands whose -m takes a message; for others, like show, it doesn't.
GIT_MESSAGE_COMMANDS = set("commit tag merge notes stash".split())
SHELLS = set("bash sh zsh dash ksh fish source .".split())
# Options of grep and sed that take no value, so the next word is the pattern.
FLAGS = re.compile(r"-[nrRiIwlLcHhoEFPsvSzUa]+")

MESSAGE_OPTION = re.compile(r"-[a-zA-Z]*m|--(message|title|body|notes|subject|description)")
MESSAGE_VALUE = re.compile(r"--(message|title|body|notes|subject|description)=")
CODE_OPTION = re.compile(r"-\w*[ceEpr]|--eval|--print|runner|eval")
ASSIGNMENT = re.compile(r"\w+\+?=")

# Code that starts another program, so a path anywhere in it may be an argument.
SPAWNS = re.compile(
    r"\b(system|popen|exec\w*|spawn\w*|check_output)\b\s*[(\"']"
    r"|\bsubprocess\b|%x|do shell script|`\s*\w+\s[^`\n]*credentials/|\bgetline\b"
)
FILE_CALL = (
    r"\b(open|read\w*|File|FileUtils|IO|Path|Data|copy\w*|move|rename|load\w*"
    r"|require\w*|contents\w*|fs|glob|include|file_get_contents|fopen|cp|mv)\b"
)
FILE_CALL_ARGUMENT = re.compile(FILE_CALL + r"[\w.]*\s*\(\s*\w*(['\"])([^'\"\n]*)")
LITERAL = re.compile(r"(['\"])([^'\"\n]*)\1")
# sed's own commands that read, write or run something.
SED_FILE_COMMAND = re.compile(r"(^|[\s;{}/|\d$])[rRwWe]\s*\S*credentials/")


class ParseError(Exception):
    pass


class Word:
    def __init__(self):
        self.text = ""
        self.quoted = False
        self.redirect = False
        self.subs = []  # (whether the output is split into words, pipelines)


class Command:
    def __init__(self):
        self.words = []
        self.heredocs = []
        self.name = ""
        self.start = 0

    def resolve_name(self):
        """Finds the command that really runs, past assignments and wrappers."""
        if self.name:
            return
        wrapped = False
        for i, word in enumerate(self.words):
            text = word.text
            if word.redirect or text in KEYWORDS or ASSIGNMENT.match(text):
                continue
            if wrapped and text.startswith("-"):
                continue
            base = os.path.basename(text)
            if base.startswith("python"):
                base = "python"
            if base in WRAPPERS:
                wrapped = True
                self.name, self.start = base, i
                continue
            known = RUNNERS | INTERPRETERS | FILE_COMMANDS | GREPS | MESSAGE_COMMANDS
            # A wrapper's option may take a value, so look past unknown words.
            if wrapped and base not in known:
                continue
            self.name, self.start = base, i
            return


class Heredoc:
    def __init__(self, delimiter, expands, strip_tabs):
        self.delimiter = delimiter
        self.expands = expands
        self.strip_tabs = strip_tabs
        self.body = ""
        self.subs = []


class Parser:
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.pending = []

    def at(self, token):
        return self.text.startswith(token, self.pos)

    def parse(self, closing=None):
        """Reads pipelines up to `closing`, or to the end of the text."""
        pipelines = []
        pipeline = [Command()]
        redirect = False
        depth = 0

        def end_pipeline():
            nonlocal pipeline
            commands = [c for c in pipeline if c.words or c.heredocs or c.name]
            if commands:
                pipelines.append(commands)
            pipeline = [Command()]

        while True:
            if self.pos >= len(self.text):
                if closing:
                    raise ParseError("unclosed substitution")
                end_pipeline()
                return pipelines
            command = pipeline[-1]
            char = self.text[self.pos]
            if char == "\n":
                self.pos += 1
                self.read_heredocs()
                end_pipeline()
            elif char in " \t\r":
                self.pos += 1
            elif self.at("\\\n"):
                self.pos += 2
            elif char == "#":
                end = self.text.find("\n", self.pos)
                self.pos = len(self.text) if end < 0 else end
            elif char == ")":
                self.pos += 1
                end_pipeline()
                if closing and not depth:
                    return pipelines
                depth = max(depth - 1, 0)
                pipeline[-1].name = ")"
            elif char == "(":
                if self.at("((") and not command.words:
                    self.skip_arithmetic()
                    continue
                self.pos += 1
                depth += 1
                if command.words:
                    end_pipeline()
            elif char in ";&|" and not self.at("&>"):
                if self.at("&&") or self.at("||"):
                    self.pos += 2
                    end_pipeline()
                elif char == "|":
                    self.pos += 2 if self.at("|&") else 1
                    pipeline.append(Command())
                else:
                    self.pos += 1
                    end_pipeline()
            elif self.at("<<") and not self.at("<<<"):
                self.pos += 2
                strip_tabs = self.at("-")
                self.pos += strip_tabs
                while self.at(" ") or self.at("\t"):
                    self.pos += 1
                word = self.read_word()
                heredoc = Heredoc(word.text, not word.quoted, strip_tabs)
                command.heredocs.append(heredoc)
                self.pending.append(heredoc)
            elif char in "<>&" and not self.at("<(") and not self.at(">("):
                operator = re.compile(r"<<<|&>>|&>|>>|>\||>&|<&|<>|<|>").match(self.text, self.pos)
                if not operator:
                    raise ParseError("unknown operator")
                # In `2>file` the digits belong to the redirection.
                if command.words and command.words[-1].text.isdigit() and self.text[self.pos - 1].isdigit():
                    command.words.pop()
                self.pos = operator.end()
                redirect = operator.group() != "<<<"
            else:
                word = self.read_word()
                word.redirect = redirect
                redirect = False
                # A case pattern's `)` looks like the end of a substitution.
                starts_command = all(w.text in KEYWORDS for w in command.words)
                if closing and word.text == "case" and starts_command:
                    raise ParseError("case inside a substitution")
                command.words.append(word)

    def skip_arithmetic(self):
        end = self.text.find("))", self.pos)
        if end < 0 or "credentials" in self.text[self.pos : end]:
            raise ParseError("unclear arithmetic")
        self.pos = end + 2

    def read_heredocs(self):
        for heredoc in self.pending:
            lines = []
            while self.pos < len(self.text):
                end = self.text.find("\n", self.pos)
                end = len(self.text) if end < 0 else end
                line = self.text[self.pos : end]
                self.pos = min(end + 1, len(self.text))
                if heredoc.strip_tabs:
                    line = line.lstrip("\t")
                if line == heredoc.delimiter:
                    break
                lines.append(line)
            heredoc.body = "\n".join(lines)
            if heredoc.expands:
                body = Parser(heredoc.body)
                word = Word()
                while body.pos < len(body.text):
                    body.read_expandable(word, quoted=True)
                heredoc.subs = word.subs
        self.pending = []

    def read_word(self):
        word = Word()
        start = self.pos
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if self.at("<(") or self.at(">("):
                self.pos += 2
                word.subs.append((True, self.parse(closing=")")))
                word.text += "<()"
            elif char in " \t\r\n;&|<>()":
                break
            elif char == "'":
                end = self.text.find("'", self.pos + 1)
                if end < 0:
                    raise ParseError("unclosed quote")
                word.text += self.text[self.pos + 1 : end]
                word.quoted = True
                self.pos = end + 1
            elif self.at("$'"):
                self.pos += 2
                word.quoted = True
                while not self.at("'"):
                    if self.pos >= len(self.text):
                        raise ParseError("unclosed quote")
                    if self.at("\\"):
                        self.pos += 1
                        escaped = self.text[self.pos : self.pos + 1]
                        word.text += {"n": "\n", "t": "\t"}.get(escaped, escaped)
                    else:
                        word.text += self.text[self.pos]
                    self.pos += 1
                self.pos += 1
            elif char == '"' or self.at('$"'):
                self.pos += 1 if char == '"' else 2
                word.quoted = True
                while not self.at('"'):
                    if self.pos >= len(self.text):
                        raise ParseError("unclosed quote")
                    self.read_expandable(word, quoted=True)
                self.pos += 1
            else:
                self.read_expandable(word, quoted=bool(ASSIGNMENT.match(word.text)))
        if self.pos == start:
            raise ParseError("expected a word")
        return word

    def read_expandable(self, word, quoted):
        """Reads one character, escape or expansion into `word`."""
        char = self.text[self.pos]
        if char == "\\":
            escaped = self.text[self.pos + 1 : self.pos + 2]
            self.pos += 2
            if escaped != "\n":
                word.text += escaped
                word.quoted = True
        elif self.at("$(("):
            self.skip_arithmetic()
            word.text += "$(())"
        elif self.at("$("):
            self.pos += 2
            word.subs.append((not quoted, self.parse(closing=")")))
            word.text += "$()"
        elif char == "`":
            self.pos += 1
            inner = ""
            while not self.at("`"):
                if self.pos >= len(self.text):
                    raise ParseError("unclosed backtick")
                if self.at("\\") and self.text[self.pos + 1 : self.pos + 2] in ("`", "\\", "$"):
                    self.pos += 1
                inner += self.text[self.pos]
                self.pos += 1
            self.pos += 1
            word.subs.append((not quoted, Parser(inner).parse()))
            word.text += "$()"
        elif self.at("${"):
            word.text += "${"
            self.pos += 2
            while not self.at("}"):
                if self.pos >= len(self.text):
                    raise ParseError("unclosed expansion")
                if self.text[self.pos] in "'\"":
                    self.pos += 1
                else:
                    self.read_expandable(word, quoted)
            word.text += "}"
            self.pos += 1
        else:
            word.text += char
            self.pos += 1


def is_folder(path):
    return os.path.basename(path.rstrip("/")) == "credentials"


def is_secret(path, folder_allowed=False):
    """True if `path` is in a credentials folder and isn't encrypted.

    Only text with a slash counts as a path. Parts are checked separately too,
    so `--file=`, `host:` and `@` don't hide a path that follows them.
    """
    for part in [path] + re.split(r"[=:@,]", path):
        if "/" not in part or "credentials" not in part.split("/"):
            continue
        if part.endswith(".enc") or (folder_allowed and is_folder(part)):
            continue
        return True
    return False


def find_secret(text):
    """Returns the first credentials path mentioned anywhere in `text`."""
    for piece in re.split(r"[\s;|&<>()'\"]+", text):
        piece = piece.rstrip(".,:`!?")
        if is_secret(piece):
            return piece
    return None


def find_secret_in_code(text):
    """Returns a credentials path that program text appears to open."""
    if SPAWNS.search(text):
        return find_secret(text)
    for match in FILE_CALL_ARGUMENT.finditer(text):
        if is_secret(match.group(3)):
            return match.group(3)
    if re.search(FILE_CALL, text):
        for match in LITERAL.finditer(text):
            literal = match.group(2)
            if not re.search(r"\s", literal) and is_secret(literal):
                return literal
    return None


def is_message(command, i):
    """True if the word is text to record or print, never a file to open."""
    if command.name in ("echo", "printf"):
        return command.words[i].quoted
    if command.name not in MESSAGE_COMMANDS:
        return False
    if command.name == "git" and not any(w.text in GIT_MESSAGE_COMMANDS for w in command.words):
        return False
    if command.name == "hc":
        return bool(re.search(r"\s", command.words[i].text))
    if MESSAGE_VALUE.match(command.words[i].text):
        return True
    previous = command.words[i - 1].text
    if MESSAGE_OPTION.fullmatch(previous):
        return True
    return command.name == "gh" and previous in ("-t", "-b", "-n")


def is_program(command, i):
    """True if the word is the pattern or script of a grep, sed or awk."""
    if command.name not in GREPS | AWKS | {"sed"}:
        return False
    if command.name not in AWKS and re.fullmatch(r"-[nErsuzi]*e", command.words[i - 1].text):
        return True
    previous = command.words[i - 1].text
    if previous.startswith("-"):
        flags = re.compile(r"-F\S+") if command.name in AWKS else FLAGS
        if not flags.fullmatch(previous):
            return False
    operands = []
    for j in range(command.start + 1, len(command.words)):
        word = command.words[j]
        # With these options the pattern is given elsewhere, so every operand
        # may be a file.
        if re.match(r"-[a-zA-Z.]*[ef]|--(regexp|file|expression|type-list)", word.text):
            return False
        if word.text and not word.redirect and not word.text.startswith("-"):
            operands.append(j)
    return operands[:1] == [i]


def is_destination(command, i):
    """True if a bare credentials folder is allowed here: as the place cp or mv
    puts files, or as a git path."""
    if command.name == "git":
        return True
    if command.name not in ("cp", "mv"):
        return False
    words = command.words
    target = re.compile(r"-[a-zA-Z]*t|--target-directory(=.*)?")
    if any(target.fullmatch(w.text) for w in words[command.start + 1 :]):
        return words[i].text.startswith("--target") or bool(target.fullmatch(words[i - 1].text))
    operands = [j for j, w in enumerate(words) if not w.redirect and not w.text.startswith("-")]
    return operands[-1] == i


def check_word(command, i, scan, code, substituted):
    word = command.words[i]
    text = word.text
    if "credentials" not in text:
        return None
    if word.redirect:
        return text if is_secret(text) else None
    spaced = bool(re.search(r"\s", text))
    if is_program(command, i):
        if command.name == "sed":
            return find_secret(text) or text if SED_FILE_COMMAND.search(text) else None
        return find_secret_in_code(text) if command.name in AWKS else None
    if scan and re.search(r"[\s;|&<>()'\"]", text):
        return find_secret(text)
    if command.name in INTERPRETERS and CODE_OPTION.fullmatch(command.words[i - 1].text):
        return find_secret_in_code(text)
    if code and spaced:
        found = find_secret_in_code(text)
        if found:
            return found
    if is_message(command, i) and not scan and (spaced or not substituted):
        return None
    if not spaced:
        return text if is_secret(text, is_destination(command, i)) else None
    # What's left is a path containing spaces, or prose for a command this
    # script doesn't know.
    if "\n" in text:
        return None
    if command.name in FILE_COMMANDS or text[0] in "/~.$":
        return text if is_secret(text, is_destination(command, i)) else None
    last = text.split()[-1]
    return last if is_secret(last, is_destination(command, i)) else None


def check(pipelines, scan=False, code=False, substituted=False):
    """Returns the first credentials path used as a file, or None.

    `scan` means the output is run or split into arguments, so a mention is
    enough. `code` means it is fed to an interpreter.
    """
    for pipeline in pipelines:
        # A group's output reaches a runner through the pipeline that starts
        # where the group ends.
        if pipeline[0].name in GROUP_ENDS and any(c.name in RUNNERS for c in pipeline[1:]):
            scan = True

    for pipeline in pipelines:
        names = {command.name for command in pipeline}
        runs = scan or bool(names & RUNNERS)
        interprets = code or bool(names & INTERPRETERS)
        for command in pipeline:
            for heredoc in command.heredocs:
                found = None
                # A heredoc after a group feeds whatever the group runs.
                if runs or command.name in GROUP_ENDS or not command.name:
                    found = find_secret(heredoc.body)
                elif interprets:
                    found = find_secret_in_code(heredoc.body)
                elif substituted and len(heredoc.body.split()) == 1:
                    found = find_secret(heredoc.body)
                for _, inner in heredoc.subs:
                    found = found or check(inner, runs, interprets, True)
                if found:
                    return found
            for i, word in enumerate(command.words):
                found = check_word(command, i, runs, interprets, substituted)
                for split, inner in word.subs:
                    found = found or check(inner, runs or split, interprets, True)
                if found:
                    return found
    return None


def all_commands(pipelines):
    for pipeline in pipelines:
        for command in pipeline:
            yield command
            for holder in command.words + command.heredocs:
                for _, inner in holder.subs:
                    yield from all_commands(inner)


def runs_own_text(pipelines):
    """Tells whether the command runs a variable or a file it writes itself.

    Returns (as shell, as interpreted code). Text put in a file or a variable
    may then be a program rather than prose.
    """
    commands = list(all_commands(pipelines))
    written = set()
    for command in commands:
        command.resolve_name()
        for i, word in enumerate(command.words):
            if word.redirect or (command.name == "tee" and i > command.start):
                written.add(os.path.basename(word.text))
    shell = code = False
    for command in commands:
        arguments = [w.text for w in command.words[command.start + 1 :] if not w.redirect]
        own = any("$" in a or os.path.basename(a) in written for a in arguments)
        if command.name == "eval" or command.name.startswith("$") or command.name in written:
            shell = True
        elif command.name in SHELLS:
            shell = shell or own
        elif command.name in INTERPRETERS:
            code = code or own
    return shell, code


def main():
    pipelines = Parser(sys.stdin.read()).parse()
    shell, code = runs_own_text(pipelines)
    found = check(pipelines, scan=shell, code=code)
    print("deny " + " ".join(found.split()) if found else "allow")


main()
