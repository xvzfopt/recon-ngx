# =====================================================================================
# Imports: External
# =====================================================================================
import copy
import os
import textwrap
import sqlite3
import socket
import requests

# =====================================================================================
# Imports: Internal
# =====================================================================================
from .base import BaseInterpreter
from recon.utils import validators
from recon.core.exceptions import *
from recon.sdk.exceptions import ModuleValidationException

# =====================================================================================
# Module Interpreter Class
# =====================================================================================
class ModuleInterpreter(BaseInterpreter):
    '''
    Module Command Interpreter for use in Module context/mode
    '''

    # =====================================================================================
    # Properties
    # =====================================================================================

    # =====================================================================================
    # Functions
    # =====================================================================================
    def __init__(self, recon, console, module):
        '''
        Constructor
        '''
        '''
        Constructor

        :param recon: The ReconNGX App instance
        :type recon: ReconNGXApp
        :param console: The console output instance
        :type console: ConsoleOutput
        :param module: The Module instance
        :type module: BaseModule
        '''
        super(ModuleInterpreter, self).__init__(recon, console)
        self._module = module
        self._workspace = self._recon.get_current_workspace()
        self.prompt = "%s[%s][%s] > " % (self._base_prompt, self._workspace.get_name(), module.get_name())

    def start(self):
        '''
        Start the Module Interpreter

        :note: Overrides base start to avoid banner print
        '''

        # =====================================================================================
        # Preload: Custom Module Commands
        # =====================================================================================
        self._console.debug("Checking for custom module commands...")

        # Load command functions
        for function_name, function in self._module.get_command_functions().items():
            setattr(self, function_name, function)
            self._console.debug("Added custom command function: %s" % function_name)

        # Load help functions
        for function_name, function in self._module.get_help_functions().items():
            setattr(self, function_name, function)
            self._console.debug("Added custom help function: %s" % function_name)

        # Load complete functions
        for function_name, function in self._module.get_complete_functions().items():
            setattr(self, function_name, function)
            self._console.debug("Added custom complete function: %s" % function_name)

        # Print Module Welcome Message
        self._module.module_welcome()

        # Start Interpreter
        while True:
            try:
                self.cmdloop()
            except KeyboardInterrupt:
                self._console.write("")
                self._console.alert("Use the 'exit' command to quit, or 'back' to leave the module")
                continue
            break

    def subcommand_caller(self, function):
        self._module.preflight()
        self._module.module_pre()
        function()

    def reload(self, new_module=None):
        '''
        Reloads the Module interpreter with a new module instance

        :param new_module: The new module instance
        :type new_module: BaseModule, optional
        '''

        self._module = new_module
        super(ModuleInterpreter, self).reload()

    # =====================================================================================
    # Command Do Functions: "info"
    # =====================================================================================
    def do_info(self, params):
        '''Shows details about the loaded module'''
        self._console.write('')

        # Print Basic Module information
        for item in ['name', 'version']:
            self._console.write(f"{item.title().rjust(10)}: {self._module.get_meta_property(item)}")

        # Display Authors
        self._console.write(f'{'Authors'.rjust(10)}:')
        for author in self._module.get_meta_property("authors"):
            self._console.write(f"{'  - '.rjust(10)}{author}")

        # Print any required Keys
        if self._module.meta.required_keys:
            self._console.write(f"{'keys'.title().rjust(10)}: {', '.join(self._module.meta.required_keys)}")
        self._console.write('')

        # Print Path/Fully Qualified Name
        self._console.write("Fully-Qualified Name (FQN)/Path:")
        self._console.write(f"{self.SPACER}{self._module.get_fqn()}")
        self._console.write('')

        # Print Module Description
        self._console.write('Description:')
        self._console.write(f"{self.SPACER}{textwrap.fill(self._module.meta.description, 100, subsequent_indent=self.SPACER)}")
        self._console.write('')

        # Print Module Option information
        self._console.write('Options:', end='')
        self._list_options(self._module.get_options())

        # Print Module Source information (TODO TBC?)
        if hasattr(self, '_default_source'):
            self._console.write('Source Options:')
            self._console.write(f"{self.SPACER}{'default'.ljust(15)}{self._default_source}")
            self._console.write(f"{self.SPACER}{'<string>'.ljust(15)}string representing a single input")
            self._console.write(f"{self.SPACER}{'<path>'.ljust(15)}path to a file containing a list of inputs")
            self._console.write(f"{self.SPACER}{'query <sql>'.ljust(15)}database query returning one column of inputs")
            self._console.write('')

        # Print Module Comments
        if self._module.meta.comments:
            self._console.write('Comments:')
            for comment in self._module.meta.comments:
                prefix = '* '
                if comment.startswith('\t'):
                    prefix = self.SPACER+'- '
                    comment = comment[1:]
                self._console.write(f"{self.SPACER}{textwrap.fill(prefix+comment, 100, subsequent_indent=self.SPACER)}")
            self._console.write('')


    # =====================================================================================
    # Command Do Functions: "options"
    # =====================================================================================
    def _do_options_list(self, params):
        '''Shows the current context options'''
        self._list_options(self._module.get_options())

    def _do_options_set(self, params):
        '''Sets a current context option'''

        # Parse option key and value
        option, value = self._parse_params(params)
        if not (option and value):
            self._help_options_set()
            return

        # Get Workspace
        workspace = self._recon.get_current_workspace()

        # Check option is a valid, known Module Option
        options = self._module.get_options()
        option_name = option.upper()
        if option_name in options:
            options[option_name] = value
            self._console.write(f"{option_name} => {value}")
            workspace.set_config_property(option_name, self._module.get_fqn(), options=options)
        else:
            self._console.error('Invalid option name.')

    def _do_options_unset(self, params):
        '''Unsets a current context option'''

        # Parse option key and value
        option, value = self._parse_params(params)
        if not option:
            self._help_options_unset()
            return

        # Check option is a valid, known Module Option
        options = self._module.get_options()
        option_name = option.upper()
        if option_name in options:
            self._do_options_set(' '.join([option_name, 'None']))
        else:
            self._console.error('Invalid option name.')

    def _do_options_reset(self, params):
        '''Resets an option to its default value'''

        # Parse option key and value
        option, value = self._parse_params(params)
        if not option:
            self._help_options_reset()
            return

        # Get Workspace
        workspace = self._recon.get_current_workspace()

        # Apply default value
        options = self._module.get_options()
        option_name = option.upper()
        if option_name in options:
            options.reset_option(option_name)
            workspace.set_config_property(option_name, self._module.get_fqn(), options=options)
        else:
            self._console.error('Invalid option name.')

    # =====================================================================================
    # Command Do Functions: "goptions"
    # =====================================================================================
    def do_goptions(self, params):
        '''Manages the global context options'''

        # Check goptions subcommand specified
        if not params:
            self.help_goptions()
            return

        # Execute goptions Command
        arg, params = self._parse_params(params)
        if arg in self._get_subcommands('goptions'):
            return getattr(self, '_do_goptions_' + arg)(params)
        else:
            self.help_goptions()

    def _do_goptions_list(self, params):
        '''Shows the global context options'''
        self._list_options()


    def _do_goptions_set(self, params):
        '''Sets a global context option'''

        # Parse option key and value
        option, value = self._parse_params(params)
        if not (option and value):
            self._help_goptions_set()
            return

        # Get Workspace
        workspace = self._recon.get_current_workspace()

        # Check option is a valid, known Global Option
        goptions = self._recon.get_options()
        option_name = option.upper()
        if option_name in goptions:
            goptions[option_name] = value
            self._console.write(f"{option_name} => {value}")
            workspace.set_config_property(option_name, options=goptions)
        else:
            self._console.error('Invalid option name.')

    def _do_goptions_unset(self, params):
        '''Unsets a global context option'''

        # Parse option key and value
        option, value = self._parse_params(params)
        if not option:
            self._help_goptions_unset()
            return

        # Check option is a valid, known Global Option
        goptions = self._recon.get_options()
        option_name = option.upper()
        if option_name in goptions:
            self._do_goptions_set(' '.join([option_name, 'None']))
        else:
            self._console.error('Invalid option name.')

    def _do_goptions_reset(self, params):
        '''Resets a global option to its default value'''

        # Parse option key and value
        option, value = self._parse_params(params)
        if not option:
            self._help_goptions_reset()
            return

        # Get Workspace
        workspace = self._recon.get_current_workspace()

        # Apply default value
        goptions = self._recon.get_options()
        option_name = option.upper()
        if option_name in goptions:
            goptions.reset_option(option_name)
            workspace.set_config_property(option_name, options=goptions)
        else:
            self._console.error('Invalid option name.')

    # =====================================================================================
    # Command Do Functions: "reload"
    # =====================================================================================
    def do_reload(self, params):
        '''Reloads the loaded module'''
        self._status = self.STATUS_RELOADED
        return True

    # =====================================================================================
    # Command Do Functions: "input"
    # =====================================================================================
    def do_input(self, params):
        '''Shows inputs based on the source option'''

        # Check if Module has a Default Source set
        if hasattr(self._module, '_default_source'):
            try:
                self._recon.validate_options()

                # Print input source information
                self._console.heading("Module SOURCE")
                source_type = self._get_source_type(self._module.get_option_value('source'))
                source_value = self._module.get_option_value('source')

                if source_type == "default":
                    self._console.write(f"{self.SPACER * 2}> [Default] {self._module._default_source}")
                elif source_type == "query" and source_value != "query":
                    self._console.write(f"{self.SPACER * 2}> [Query] {" ".join(source_value.split()[1:])}")
                else:
                    self._console.write(f"{self.SPACER * 2}> Literal SOURCE value")

                inputs = self._get_source_entries(source_value, self._module._default_source, False)
                self._console.table([[x] for x in inputs], header=['Module Inputs'])
            except Exception as e:
                self._console.print_exception()
        else:
            self._console.output('Source option not available for this module.')
            
    # =====================================================================================
    # Command Do Functions: "run"
    # =====================================================================================
    def do_run(self, params):
        '''Runs the loaded module'''
        inputs = []

        # Check for run support
        if not self._module.is_runnable():
            self._console.error("Module is not runnable. See 'help' for module commands")
            return

        # Run the Module!
        try:
            # Process Inputs
            if hasattr(self._module, '_default_source'):
                inputs = self._get_source_entries(self._module.get_option_value('source'), self._module._default_source)
                self._module._validate_inputs(inputs)

            self._recon.validate_options(self._module)
            if self._module.preflight():
                self._module.run(inputs)
        # Handler: Keyboard Interrupts from user
        except KeyboardInterrupt:
            self._console.write("")
        # Handler: Connection Timeouts
        except (requests.exceptions.Timeout, socket.timeout):
            self._console.print_exception()
            self._console.error('A request took too long to complete. If the issue persists, increase the global TIMEOUT option.')
        # Handler: Validation Exception
        except (validators.ValidationException, ModuleValidationException):
            self._console.print_exception()
        # Handler: Unexpected exceptions/errors
        except Exception:
            self._console.print_exception()
            self._console.error('Something broken? See https://github.com/xvzfopt/recon-ngx/wiki/Troubleshooting#issue-reporting.')

        # Post run
        # TODO : To be reviewed. _summary_counts doesn't actually seem to be used anywhere??
        # TODO: Actually.. it's used by the web server. Check this
        # finally:
        #     # print module summary
        #     if self._summary_counts:
        #         self._console.heading('Summary', level=0)
        #         for table in self._summary_counts:
        #             new = self._summary_counts[table]['new']
        #             cnt = self._summary_counts[table]['count']
        #             if new > 0:
        #                 method = getattr(self, 'alert')
        #             else:
        #                 method = getattr(self, 'output')
        #             method(f"{cnt} total ({new} new) {table} found.")
        
    # =====================================================================================
    # Command Do Functions: "modules"
    # =====================================================================================
    def _do_modules_load(self, params):
        '''Loads a module'''

        # Check target module specified
        if not params:
            self._help_modules_load()
            return

        # finds any modules that contain params
        mm = self._recon.get_module_manager()
        modules = mm.find_matching_installed_modules(params)

        # Error: No matching modules found, OR multiple
        if len(modules) != 1:
            if not modules:
                self._console.error('Invalid module name.')
            else:
                self._console.output(f"Multiple modules match '{params}'.")
                self._list_modules(modules)
            return

        # Load Module
        self._recon.open_module(modules[0])

        # TODO - Review This
        # # compensation for stdin being used for scripting and loading
        # if framework.Framework._script:
        #     end_string = sys.stdin.read()
        # else:
        #     end_string = 'EOF'
        #     framework.Framework._load = 1
        # sys.stdin = io.StringIO(f"modules load {modules[0]}{os.linesep}{end_string}")

        return True

    # =====================================================================================
    # Help override
    # =====================================================================================
    def do_help(self, arg):
        'List available commands with "help" or detailed help with "help cmd".'
        if arg:
            return super(ModuleInterpreter, self).do_help(arg)
        self._print_help(dir(self._module), "Module Commands")
        self._print_help(self.get_names())

    def completenames(self, text, *ignored):
        '''
        Module Interpreter completenames override. Ensures that custom mdoule complete functions
        are taken into account
        '''
        dotext = 'do_'+text
        return [a[3:] for a in self.get_names() + dir(self._module) if a.startswith(dotext)]

    # =====================================================================================
    # Auto-completion Functions: goptions
    # =====================================================================================
    def complete_goptions(self, text, line, *ignored):
        '''
        Auto-completion for goptions commands

        :param text: The subcommand text to auto-complete, which has been typed so far
        :type text: str
        :param line: The entire line that has been typed so far
        :type line: str
        :returns: List of matching subcommands, if found
        :rtype: list
        '''
        arg, params = self._parse_params(line.split(' ', 1)[1])
        subs = self._get_subcommands('goptions')

        # If directly matching sub-command found, auto-complete that
        if arg in subs:
            return getattr(self, '_complete_goptions_'+arg)(text, params)

        # Else return all available matching commands
        return [sub for sub in subs if sub.startswith(text)]

    def _complete_goptions_list(self, text, *ignored):
        '''
        Auto-completion for goptions command: list
        Placeholder: currently we have nothing more to provide for this command

        :param text: The subcommand text to auto-complete, which has been typed so far
        :type text: str
        :returns: List of matching subcommands, if found
        :rtype: list
        '''
        return []

    def _complete_goptions_set(self, text, *ignored):
        '''
        Auto-completion for goptions command: set
        Searches all global options for an option that matches

        :param text: The option name to auto-complete, which has been typed so far
        :type text: str
        :returns: List of matching subcommands, if found
        :rtype: list
        '''
        return [x for x in self._recon.get_options() if x.startswith(text.upper())]
    # Auto-complete goptions "unset" in same way as set
    _complete_goptions_unset = _complete_goptions_reset = _complete_goptions_set

    # =====================================================================================
    # Auto-completion Functions: options
    # =====================================================================================
    def _complete_options_set(self, text, *ignored):
        '''
        Auto-completion for options command: set
        Searches all Module options for an option that matches

        :param text: The option name to auto-complete, which has been typed so far
        :type text: str
        :returns: List of matching subcommands, if found
        :rtype: list
        '''
        return [x for x in self._module.get_options() if x.startswith(text.upper())]
    # Auto-complete options "unset" in same way as set
    _complete_options_unset = _complete_options_reset = _complete_options_set

    # =====================================================================================
    # Auto-completion functions: reload
    # =====================================================================================
    def complete_reload(self, text, *ignored):
        '''
        Auto-completion for reload command

        :param text: The option name to auto-complete, which has been typed so far
        :type text: str
        :returns: List of matching subcommands, if found
        :rtype: list
        '''
        return []

    # =====================================================================================
    # Command Help Functions
    # =====================================================================================
    def help_goptions(self):
        self._console.write(getattr(self, 'do_goptions').__doc__)
        self._console.write(f"{os.linesep}Usage: goptions <{'|'.join(self._get_subcommands('goptions'))}> [...]{os.linesep}")

    def _help_goptions_set(self):
        self._console.write(getattr(self, '_do_goptions_set').__doc__)
        self._console.write(f"{os.linesep}Usage: goptions set <option> <value>{os.linesep}")

    def _help_goptions_unset(self):
        self._console.write(getattr(self, '_do_goptions_unset').__doc__)
        self._console.write(f"{os.linesep}Usage: goptions unset <option>{os.linesep}")

    def _help_goptions_reset(self):
        self._console.write(getattr(self, '_do_goptions_reset').__doc__)
        self._console.write(f"{os.linesep}Usage: goptions reset <option>{os.linesep}")

    # =====================================================================================
    # Getters
    # =====================================================================================
    def get_module(self):
        '''
        Returns the current module instance

        :returns: The Module instance associated with this interpreter
        :rtype: BaseModule
        '''
        return self._module

    # =====================================================================================
    # Internal Helpers
    # =====================================================================================
    def _print_help(self, functions, title_override=None):
        '''
        Prints Command help specifically for the module interpreter

        :param functions: The list of available functions that the user can interact with
        :type functions: list
        :param title_override: Optional title override
        :type title_override: str
        '''
        cmds_doc = []
        cmds_undoc = []
        topics = set()

        # Process Topics
        for function in functions:
            if function.startswith('help_'):
                topics.add(function[5:])
        functions.sort()

        # Process functions
        for function in functions:
            if function.startswith('do_'):
                command = function[3:]

                # Check for duplicates
                if command in cmds_doc or command in cmds_undoc:
                    continue

                if command in topics:
                    cmds_doc.append(command)
                    topics.remove(command)
                elif getattr(self, function).__doc__:
                    cmds_doc.append(command)
                else:
                    cmds_undoc.append(command)

        # Process Title
        title = self.doc_header
        if title_override:
            title = title.replace("General Commands", title_override)

        # Print Help Documentation
        self.stdout.write("%s\n"%str(self.doc_leader))
        self.print_topics(title, cmds_doc, 15,80)
        self.print_topics(self.misc_header,  sorted(topics),15,80)
        self.print_topics(self.undoc_header, cmds_undoc, 15,80)

    def _get_source_type(self, source_value):
        '''
        Gets the source type for the specified SOURCE option value

        :param source_value: The source value to get the type of
        :type source_value: str
        '''
        source_type = "literal"

        source_components = source_value.split()
        if source_components[0] == "default":
            source_type = "default"
        elif len(source_components) > 1 and source_components[0] == "query":
            source_type = "query"

        return source_type

    def _get_source_entries(self, source_value, default_source, exception_if_empty=True):
        '''
        Resolves and gets the source entries (input data) for the Module, from the provided SOURCE value

        :param source_value: The current value of the SOURCE option
        :type source_value: str
        :param default_source: The default SOURCE value of the module
        :type default_source: str
        :param exception_if_empty: Whether an exception should be thrown if there are no entries found
        :type exception_if_empty: bool
        :returns: The list of source entries/items
        :rtype: list
        '''
        entries = []

        # =====================================================================================
        # Process Source: Database Query
        # =====================================================================================
        source_type = self._get_source_type(source_value)
        if source_type in ['query', 'default']:
            workspace = self._recon.get_current_workspace()
            db = workspace.get_db()

            query = default_source
            if source_type == "query":
                query = " ".join(source_value.split()[1:])

            try:
                results = db.query(query)
            except sqlite3.OperationalError as oe:
                raise ReconNGXException("Invalid source query: %s --> %s" % (type(oe).__name__, oe))

            # Process Results
            if results and len(results[0]) > 1:
                entries += [x[:len(x)] for x in results]
            else:
                entries += [x[0] for x in results]

        # =====================================================================================
        # Process Source: File
        # =====================================================================================
        elif os.path.isfile(source_value):
            entries += open(source_value).read().split()

        # =====================================================================================
        # Process Source: Source value itself (literal)
        # =====================================================================================
        else:
            entries.append(source_value)

        # Check we have some sources to use
        if not entries and exception_if_empty:
            raise ReconNGXException(
                "Source contains no input. There are no entries to run the module against."
                " Check inputs with the 'input' command, and adjust the SOURCE option value as needed."
            )

        return entries