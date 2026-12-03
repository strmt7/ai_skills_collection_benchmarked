require 'json'
require 'strscan'
require 'yaml'
require 'active_support/core_ext/object/blank'
require 'active_support/core_ext/hash/indifferent_access'
require 'active_support/core_ext/string/inflections'
if ARGV.length != 3
  abort 'Usage: ruby reproduce.rb <pinned GitLab tree> <sample YAML> <archived workflow YAML>'
end
root, sample, archived = ARGV.map { |path| File.realpath(path) }
require File.join(root, 'gems/gitlab-utils/lib/gitlab/utils/strong_memoize')
source = File.join(root, 'lib/gitlab/ci/pipeline/expression')
require source
expression = Gitlab::Ci::Pipeline::Expression
expression.const_set(:Lexeme, Module.new)
lexemes = expression::Lexeme
Dir["#{source}/lexeme/*.rb"].sort.each do |path|
  name = File.basename(path, '.rb').split('_').map(&:capitalize).join
  lexemes.autoload(name.to_sym, path)
end
%w[token lexer parser statement].each do |name|
  expression.autoload(name.capitalize.to_sym, "#{source}/#{name}")
end

configuration = YAML.safe_load_file(sample)
workflow = configuration.fetch('workflow').fetch('rules')
verify_job = configuration.fetch('verify').fetch('rules')
raise 'the verify job must select every admitted pipeline' unless verify_job == [{'when' => 'on_success'}]
raise 'unexpected workflow rule shape' unless workflow.all? { |rule| rule.fetch('if').is_a?(String) }

# Evaluate the expressions with GitLab's parser, then select the first matching rule.
# The harness uses the documented rule order and loads only the expression implementation.
#
# @param rules [Array<Hash>] ordered rules with optional string conditions
# @param source [String] pipeline event source
# @param variables [Hash] project variables indexed by name
# @return [String] selected rule action, or no_match when every condition is false
# @raise [RuntimeError] if GitLab rejects a rule condition
def decision(rules, source, variables = {})
  values = ActiveSupport::HashWithIndifferentAccess.new(variables.merge(CI_PIPELINE_SOURCE: source))
  statements = rules.map do |rule|
    source_condition = rule['if']
    statement = source_condition && Gitlab::Ci::Pipeline::Expression::Statement.new(source_condition, values)
    raise 'the real GitLab parser rejected a condition' if statement && !statement.valid?
    [rule, statement]
  end
  result = statements.find { |_, statement| statement.nil? || statement.truthful? }
  result ? result[0].fetch('when', 'on_success') : 'no_match'
end

branch_with_open_mr = {CI_COMMIT_BRANCH: 'topic', CI_OPEN_MERGE_REQUESTS: 'team/project!7'}
entries = [
  ['branch push without MR', 'push', {CI_COMMIT_BRANCH: 'topic'}, 'on_success'],
  ['branch push with MR', 'push', branch_with_open_mr, 'never'],
  ['merge-request event', 'merge_request_event', {CI_MERGE_REQUEST_ID: '7'}, 'on_success'],
  ['tag push', 'push', {CI_COMMIT_TAG: 'v1.0'}, 'on_success'],
  ['schedule with MR', 'schedule', branch_with_open_mr, 'on_success'],
  ['trigger with MR', 'trigger', branch_with_open_mr, 'on_success'],
  ['downstream pipeline with MR', 'pipeline', branch_with_open_mr, 'on_success'],
  ['web event outside example scope', 'web', branch_with_open_mr, 'no_match'],
  ['child event outside example scope', 'parent_pipeline', branch_with_open_mr, 'no_match'],
  ['push without a branch or tag', 'push', {}, 'no_match'],
  ['main push with MR', 'push', branch_with_open_mr.merge(CI_COMMIT_BRANCH: 'main'), 'never'],
  ['unrecognized event', 'other', {}, 'no_match'],
]
observed = entries.map do |description, source, variables, expected|
  actual = decision(workflow, source, variables)
  raise "unexpected event result for #{description}: #{actual}" unless actual == expected
  {case: description, event: source, decision: actual}
end
job_decisions = entries.zip(observed).map do |entry, pipeline|
  _, source, variables, expected = entry
  action = pipeline.fetch(:decision) == 'on_success' ? decision(verify_job, source, variables) : 'no_pipeline'
  expected_action = expected == 'on_success' ? 'on_success' : 'no_pipeline'
  raise "unexpected verify job action for #{pipeline.fetch(:case)}" unless action == expected_action
  {case: pipeline.fetch(:case), verify: action}
end
prior = YAML.safe_load_file(archived).fetch('workflow').fetch('rules')
old_push = decision(prior, 'push', branch_with_open_mr.merge(CI_COMMIT_BRANCH: 'main'))
old_merge_request = decision(prior, 'merge_request_event', {CI_MERGE_REQUEST_ID: '7'})
raise 'archived overlap control differs' unless old_push == 'on_success' && old_merge_request == 'on_success'
puts JSON.generate({ruby_version: RUBY_VERSION, conditions_validated: workflow.size, event_decisions: observed,
                    job_decisions: job_decisions,
                    archived_main_push_and_merge_request_both_admitted: true, gitlab_expression_evaluator: true,
                    full_gitlab_instance_invoked: false, counted_model_attempts: 0})
